"""Şikayet ve moderasyon paneli uç noktaları (WBS-15.1, #51; FR-46 – FR-50, NFR-20).

`/reports` her kullanıcıya, `/moderation/*` yalnızca moderatörlere açıktır (FR-03).
Kulüp başvurusu kararı da burada (FR-51, US-33).
"""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.club_views import club_out
from app.api.deps import get_current_user, require_role
from app.api.participation_views import user_summary
from app.api.routers.ratings import dispute_out
from app.core.database import get_db
from app.models.user import User, UserRole
from app.repositories import users
from app.schemas.club import ClubOut
from app.schemas.moderation import (
    AuditEntry,
    AuditPage,
    CaseBoard,
    CaseBoardListing,
    CaseBoardMessage,
    CaseDecision,
    ClubRequestDecision,
    KeywordCreate,
    KeywordOut,
    KeywordPage,
    QueueItem,
    QueuePage,
    QueueReport,
    QueueSubject,
    ReinstateRequest,
    ReportCreate,
    ReportOut,
    SuspendedUser,
    SuspendedUserPage,
    SuspensionOut,
    SuspensionRequest,
)
from app.schemas.rating import DisputeDecision, DisputeOut
from app.services import board_service
from app.services import moderation_admin as service

reports_router = APIRouter(tags=["reports"])
router = APIRouter(prefix="/moderation", tags=["moderation"])
moderator_only = require_role(UserRole.MODERATOR)

PageQuery = Query(default=1, ge=1)
PageSizeQuery = Query(default=20, ge=1, le=100, alias="pageSize")


@reports_router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(
    data: ReportCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ReportOut:
    """FR-47, US-29. Aynı hedefi ikinci kez şikayet etmek 409 ALREADY_EXISTS döner."""
    report = service.create_report(
        db, user, data.target_type, data.target_id, data.reason, data.comment
    )
    return ReportOut(id=report.id, status="open", created_at=report.created_at)


_FLAG_SOURCES = frozenset({"gemini", "keyword_fallback", "gemini_recheck"})


def _item(entry: service.QueueEntry) -> QueueItem:
    case = entry.case
    source = (
        case.source if case.kind == "flagged_content" and case.source in _FLAG_SOURCES else None
    )
    return QueueItem(
        id=case.id,
        kind=case.kind,
        status=case.status,
        subject=QueueSubject(type=entry.subject_type, id=case.content_id, preview=entry.preview),
        concerned_user=user_summary(entry.concerned_user) if entry.concerned_user else None,
        reason=entry.reason,
        source=source,
        report_count=entry.report_count,
        reports=[
            QueueReport(
                id=view.report.id,
                reporter=user_summary(view.reporter) if view.reporter else None,
                reason=view.report.reason,
                comment=view.report.comment,
                created_at=view.report.created_at,
            )
            for view in entry.reports
        ],
        available_actions=entry.actions,
        decision=case.decision,
        decision_reason=case.decision_reason,
        created_at=case.created_at,
    )


@router.get("/queue", response_model=QueuePage)
def get_queue(
    kinds: list[str] | None = Query(default=None, alias="kind"),
    status_filter: str = Query(default="open", alias="status", pattern="^(open|resolved)$"),
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    _moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> QueuePage:
    """FR-48, US-30-S1: şikayetler, işaretlenen içerik ve kulüp başvuruları, tarihe göre
    (en eski önce)."""
    entries, total = service.queue(db, kinds, status_filter, page, page_size)
    return QueuePage(
        page=page, page_size=page_size, total_items=total, items=[_item(e) for e in entries]
    )


@router.post("/cases/{case_id}/decision", response_model=QueueItem)
def decide(
    case_id: uuid.UUID,
    data: CaseDecision,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> QueueItem:
    """FR-49: geri getir veya kaldır; yazara gerekçeyle bildirim gider."""
    case = service.decide(db, moderator, case_id, data.action, data.reason)
    return _item(service.entry(db, case))


@router.get("/cases/{case_id}/board", response_model=CaseBoard)
def case_board(
    case_id: uuid.UUID,
    after: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=board_service.MAX_PAGE),
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> CaseBoard:
    """#170: açık vakanın ilan panosu, salt okunur (silinen ve gizlenen mesajlar dahil)."""
    case, listing, items, cursor = service.case_board(db, moderator, case_id, after, limit)
    highlighted = case.content_id if case.content_type == "message" else None
    return CaseBoard(
        case_id=case.id,
        listing=CaseBoardListing(id=listing.id, title=listing.title),
        items=[
            CaseBoardMessage(
                id=m.id,
                author=(user_summary(m.author) if m.author and not m.author.is_deleted else None),
                body=m.body,
                status=service.board_message_status(m),
                deleted_at=m.deleted_at,
                highlighted=m.id == highlighted,
                created_at=m.created_at,
            )
            for m in items
        ],
        next_cursor=cursor,
    )


@router.post("/club-requests/{club_id}/decision", response_model=ClubOut)
def decide_club_request(
    club_id: uuid.UUID,
    data: ClubRequestDecision,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> ClubOut:
    """FR-51, US-33: onayda kulüp aktif olur ve başvuran ilk yönetici olur (FR-14.2);
    reddederken gerekçe zorunlu. İki durumda da başvurana bildirim gider (FR-27.3)."""
    club = service.decide_club_request(db, moderator, club_id, data.decision, data.reason)
    return club_out(db, club, moderator)


@router.post("/disputes/{dispute_id}/decision", response_model=DisputeOut)
def decide_dispute(
    dispute_id: uuid.UUID,
    data: DisputeDecision,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> DisputeOut:
    """FR-57.3, FR-57.4, US-45: kabul no-show'u kaldırır ve güven puanı yeniden hesaplanır
    (FR-36.3), pencere kapanmış olsa da. İki durumda da kullanıcıya bildirim gider (FR-27.3)."""
    dispute = service.decide_dispute(db, moderator, dispute_id, data.decision, data.reason)
    return dispute_out(dispute)


@router.put("/users/{user_id}/suspension", response_model=SuspensionOut)
def suspend(
    user_id: uuid.UUID,
    data: SuspensionRequest,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> SuspensionOut:
    """FR-50, FR-56: giriş yapamaz, oturumları kapanır, yaklaşan ilanları iptal edilir."""
    result = service.suspend(
        db, moderator, user_id, data.type == "permanent", data.until, data.reason
    )
    return SuspensionOut(
        user_id=result.user.id,
        status="banned" if result.user.banned_at else "suspended",
        until=result.user.suspended_until,
        cancelled_listings=result.cancelled_listings,
    )


@router.get("/suspensions", response_model=SuspendedUserPage)
def list_suspensions(
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    _moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> SuspendedUserPage:
    """FR-50.3: askıdaki ve yasaklı kullanıcılar, en yeni karar önce; süresi dolan askı ve
    silinmiş hesaplar listelenmez. Geri açma: POST /moderation/users/{userId}/reinstatement."""
    rows, total = service.suspensions(db, page, page_size)
    return SuspendedUserPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[
            SuspendedUser(
                user=user_summary(row.user),
                status="banned" if row.user.banned_at else "suspended",
                until=None if row.user.banned_at else row.user.suspended_until,
                reason=row.user.suspension_reason,
                decided_by=user_summary(row.decided_by) if row.decided_by else None,
                decided_at=row.decided_at,
            )
            for row in rows
        ],
    )


@router.post("/users/{user_id}/reinstatement", status_code=status.HTTP_204_NO_CONTENT)
def reinstate(
    user_id: uuid.UUID,
    data: ReinstateRequest,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> Response:
    """FR-50.3, NFR-20: askıyı veya yasağı gerekçeyle kaldırır ve işlem kaydına yazar."""
    service.reinstate(db, moderator, user_id, data.reason)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _keyword(record) -> KeywordOut:
    return KeywordOut(
        id=record.id,
        keyword=record.keyword,
        category=record.category,
        created_at=record.created_at,
    )


@router.get("/keywords", response_model=KeywordPage)
def list_keywords(
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    _moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> KeywordPage:
    items, total = service.list_keywords(db, page, page_size)
    return KeywordPage(
        page=page, page_size=page_size, total_items=total, items=[_keyword(k) for k in items]
    )


@router.post("/keywords", response_model=KeywordOut, status_code=status.HTTP_201_CREATED)
def add_keyword(
    data: KeywordCreate, moderator: User = Depends(moderator_only), db: Session = Depends(get_db)
) -> KeywordOut:
    """FR-46, US-41-S3: eklenen kelime bir sonraki denetimde kullanılır."""
    return _keyword(service.add_keyword(db, moderator, data.keyword, data.category))


@router.delete("/keywords/{keyword_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_keyword(
    keyword_id: uuid.UUID,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> Response:
    service.remove_keyword(db, moderator, keyword_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/audit-log", response_model=AuditPage)
def audit_log(
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    _moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> AuditPage:
    """NFR-20: en yeni önce."""
    items, total = service.audit_log(db, page, page_size)
    entries = []
    for action in items:
        moderator = users.get_by_id(db, action.moderator_id) if action.moderator_id else None
        entries.append(
            AuditEntry(
                id=action.id,
                moderator=user_summary(moderator) if moderator else None,
                action=action.action,
                target_type=action.target_type,
                target_id=action.target_id,
                reason=action.reason,
                created_at=action.created_at,
            )
        )
    return AuditPage(page=page, page_size=page_size, total_items=total, items=entries)

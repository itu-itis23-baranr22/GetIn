// Provisional OpenAPI example: ClubPending (POST /clubs).
export const createClubPendingResponse = {
  status: 201,
  body: {
    id: "c1ab2cd3-4e5f-4a6b-9c7d-8e9f0a1b2c3d",
    name: "İTÜ Dağcılık Kulübü",
    university: {
      id: "0f1e2d3c-4b5a-4968-8776-655443322110",
      name: "İstanbul Teknik Üniversitesi"
    },
    description: "Hafta sonu yürüyüşleri, kamp ve tırmanış eğitimleri.",
    logoUrl: null,
    memberCount: 1,
    status: "pending",
    createdAt: "2026-11-20T16:30:00+03:00",
    viewer: {
      role: "admin",
      membershipRequestStatus: null
    }
  },
} as const;

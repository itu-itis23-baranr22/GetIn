# Software Engineering — Design Specification

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Design Specification |
| **Project title** | GetIn |
| **Group name / number** | Iterate |
| **Group members** | Elif Işıl Özhan — 150230035, Aleyna Polat — 150220058, Elif Züleyha Taçyıldız — 150220074, Hakan Taha Işık — 150220047, Rojhat Baran — 150220048, AI Agent |
| **Instructor** | Muhammet Alpaslan Tavukçu |
| **Submission date** | |
| **Document version** | 1.0 |

**Revision history**

| Version | Date | Changes |
|---|---|---|
| 1.0 | | First release. |

<!--
Working notes for the team. Delete this comment and every "Owner" comment before the release.
- Each member writes their own sections and commits them from their own account to the docs/design-spec branch.
- Run `git pull` before you start and before you push; edit only your own sections.
- Write each piece of information once. Link to the Requirements Specification (FR/NFR/UC IDs), the API contract (docs/api/openapi.yaml) and the Test Specification instead of copying from them.
- Describe how the system is built here; what the system does stays in the Requirements Specification.
- Diagrams: Mermaid code blocks.
-->

---

## 1. Introduction

<!-- Owner: Rojhat Baran. Purpose and scope of this document in a few sentences; the documents it is based on (Requirements Specification v1.1, Requirements Analysis v1.0, API contract) with links. -->

### 1.1 Purpose and scope

### 1.2 References

---

## 2. Architecture

<!-- Owner: Elif Işıl Özhan. -->

### 2.1 Architectural style and rationale

<!-- The chosen style (e.g. client-server, modular layered monolith, REST) and why; the alternative that was considered (e.g. microservices) in a short comparison. -->

### 2.2 Component view

<!-- One diagram: web client, mobile client, backend modules (auth, profiles, listings, participation, notifications, message board, moderation, recommendations, natural-language extraction), database and external services. One line per component. -->

### 2.3 Backend layers

<!-- Router, service and repository layers: what each layer does and which layer may call which. -->

### 2.4 Cross-cutting concerns

<!-- Authentication and sessions, error format, background jobs, behaviour when an external service is unavailable (NFR-11). -->

---

## 3. Database Design

<!-- Owner: Aleyna Polat. Content of docs/design/database-schema.md from PR #73: conventions, ER diagram, tables, privacy measures, migration chain. -->

### 3.1 Conventions

### 3.2 Entity-relationship diagram

### 3.3 Tables

### 3.4 Privacy and data protection

### 3.5 Migrations

---

## 4. API Design

<!-- Owner: Elif Işıl Özhan. The full contract stays in docs/api/openapi.yaml; here only the conventions and an overview. -->

### 4.1 Conventions

<!-- Base path, authentication, error body and codes, pagination, ids and timestamps. -->

### 4.2 Endpoint overview

<!-- One table: resource, method and path, requirement IDs. -->

---

## 5. Class and Sequence Diagrams

<!-- Owner: Elif Züleyha Taçyıldız. -->

### 5.1 Class diagrams

<!-- Main backend classes per module (models, services) and their relations. -->

### 5.2 Sequence diagrams

<!-- Key flows through the real components, for example: sign-up and school e-mail verification, creating a listing from a natural-language description, join request with approval and waitlist, content moderation of a listing or bio. -->

---

## 6. AI Component Design

<!-- Owner: Rojhat Baran. -->

### 6.1 Recommendation engine

### 6.2 Content moderation

### 6.3 Natural-language listing extraction

### 6.4 Shared design decisions

<!-- Model choice, data sent to the AI service (NFR-05.3), fallbacks (NFR-11), limits and cost; how the components are tested is in the Test Specification. -->

---

## 7. Deployment View

<!-- Owner: Aleyna Polat. Content of docs/design/deployment-view.md from PR #73. -->

### 7.1 Deployment diagram

### 7.2 Environments and release flow

### 7.3 Configuration and secrets

### 7.4 Design decisions and constraints

---

## 8. Requirements Traceability

<!-- Owner: Rojhat Baran. One table: requirement group (FR/NFR IDs) → component (Section 2.2) → endpoints (Section 4.2) → tables (Section 3.3). -->

// 명세(docs/api/openapi.yaml)에서 생성한 타입의 짧은 이름.
// schema.d.ts는 `npm run gen:api`로만 바꾼다 — 손으로 고치지 않는다 (CLAUDE.md 절대 하지 말 것 §7).
import type { components, operations, paths } from "./schema";

type S = components["schemas"];

export type { operations, paths };

export type ApiErrorBody = S["Error"];
export type DateRange = S["DateRange"];
export type SchoolBrief = S["SchoolBrief"];
export type SignupSchool = S["SignupSchool"];
export type DocType = S["DocType"];
export type MyVerification = S["MyVerification"];
export type Dept = S["Dept"];
export type Job = S["Job"];
export type Me = S["Me"];

export type CourseHelp = S["CourseHelp"];
export type RoadmapCourse = S["RoadmapCourse"];
export type Term = S["Term"];
export type Roadmap = S["Roadmap"];

export type RoundBrief = S["RoundBrief"];
export type CertBrief = S["CertBrief"];
export type CertCard = S["CertCard"];
export type Eligibility = S["Eligibility"];
export type LinkedCourse = S["LinkedCourse"];
export type ExamSubject = S["ExamSubject"];
export type Round = S["Round"];
export type CertDetail = S["CertDetail"];

export type CalendarEvent = S["Event"];
export type EventInput = S["EventInput"];
export type EventPatch = S["EventPatch"];
export type DayLoad = S["DayLoad"];

export type UserCourse = S["UserCourse"];
export type Progress = S["Progress"];
export type Recommendations = S["Recommendations"];
export type TodoItem = S["TodoItem"];
export type UserCert = S["UserCert"];
export type AdminVerification = S["AdminVerification"];
export type AdminUser = S["AdminUser"];
export type UserCertInput = S["UserCertInput"];
export type Activity = S["Activity"];
export type ActivityInput = S["ActivityInput"];
/** 챗봇 (BE-11 · FE-12, 명세 POST /chat) */
export type ChatIn = S["ChatIn"];
export type ChatOut = S["ChatOut"];
export type ChatSource = S["ChatSource"];

export type PortfolioBody = NonNullable<operations["exportPortfolioPdf"]["requestBody"]>["content"]["application/json"];
export type PortfolioSection = NonNullable<PortfolioBody["sections"]>[number];

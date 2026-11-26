// Types generated from the API's OpenAPI schema. Regenerate with `make openapi`.
import type { components, paths } from "./schema";

export type { components, paths };

type Schemas = components["schemas"];
export type Me = Schemas["MeOut"];
export type UserSettings = Schemas["SettingsOut"];
export type UserSettingsPatch = Schemas["SettingsPatch"];

export type Job = Schemas["JobOut"];
export type JobListItem = Schemas["JobListItem"];
export type JobList = Schemas["JobListOut"];
export type JobFacets = Schemas["JobFacetsOut"];
export type BoardCard = Schemas["BoardCardOut"];
export type Board = Schemas["BoardOut"];
export type BoardStatus = BoardCard["status"];
export type ManualStatus = Schemas["MoveCardIn"]["status"];
export type ApplicationSummary = Schemas["ApplicationSummary"];

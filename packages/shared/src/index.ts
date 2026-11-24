// Types generated from the API's OpenAPI schema. Regenerate with `make openapi`.
import type { components, paths } from "./schema";

export type { components, paths };

type Schemas = components["schemas"];
export type Me = Schemas["MeOut"];
export type UserSettings = Schemas["SettingsOut"];
export type UserSettingsPatch = Schemas["SettingsPatch"];

import { titleCase } from "@/lib/format";
import { TRANSLATIONS, type Lang } from "@/lib/i18n/translations";

/** Readable names for rule codes. Descriptions come from the API, not from here. */
export const flagLabel = (code: string, lang: Lang = "en") => TRANSLATIONS[lang].flags[code] ?? titleCase(code);

export const CASE_STATUS_LABELS = TRANSLATIONS.en.caseStatus;
export const caseStatusLabel = (status: keyof typeof TRANSLATIONS.en.caseStatus, lang: Lang = "en") =>
  TRANSLATIONS[lang].caseStatus[status];

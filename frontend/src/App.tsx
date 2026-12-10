import { useEffect, useState } from "react";
import { I18N_COPY, type Locale, isReviewedLanguage } from "./i18n";
import {
  type AdvisorDaysResponse,
  type OutlookResponse,
  type SoilCardParseResponse,
  type WeatherResponse,
  fetchAdvisorDays,
  fetchOutlook,
  fetchWeather,
  saveFieldOnServer,
} from "./api/client";
import { useCachedQuery } from "./api/useCachedQuery";
import {
  type Answers,
  BCP47_BY_LOCALE,
  ENUM_TO_UI,
  type FieldLocation,
  RAIN_UI_TO_ENUM,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type SavedField,
  type Screen,
  type SoilCardValues,
  WATER_UI_TO_ENUM,
  getAnonymousId,
} from "./engine/advisor";
import type { RainLevel, Season, SoilType, WaterSource } from "./api/types";
import { ActionLoading, StickerToast } from "./components/Chrome";
import { AdvisorDaysSheet, MandiSheet, PlannerSheet } from "./components/FieldSheets";
import { LanguagePicker, LocationScreen, Splash } from "./screens/OnboardingScreens";
import { HomeScreen } from "./screens/HomeScreen";
import { AnswerReviewScreen, QuestionFlowScreen } from "./screens/QuestionFlowScreen";
import { ResultsScreen } from "./screens/ResultsScreen";
import { ScanFlowScreen, SoilCardReviewScreen } from "./screens/SoilCardScreens";
import { MyFieldsScreen, SeasonCheckInScreen } from "./screens/FieldsScreens";
import { AskAdvisorScreen } from "./screens/AskAdvisorScreen";
import { HowItWorksScreen, SettingsScreen, SystemStatesScreen } from "./screens/SettingsScreens";

export default function App() {
  const [screen, setScreen] = useState<Screen>("splash");
  const [locale, setLocale] = useState<Locale>("en");
  const [languageLabel, setLanguageLabel] = useState("English");
  const [fieldColor, setFieldColor] = useState("marigold");
  const [flooding, setFlooding] = useState(false);
  const [listening, setListening] = useState(false);
  const [questionStart, setQuestionStart] = useState(0);
  const [dismissedAiNotice, setDismissedAiNotice] = useState<Record<string, boolean>>({});
  const [answers, setAnswers] = useState<Answers>({
    soil: "",
    season: "Kharif",
    rain: "Medium",
    water: "",
  });
  const [fields, setFields] = useState<SavedField[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("crop-advisor-fields") || "[]") as SavedField[];
    } catch {
      return [];
    }
  });
  const [activeField, setActiveField] = useState<SavedField | null>(null);
  const [voiceOn, setVoiceOn] = useState(true);
  const [textSize, setTextSize] = useState(1);
  const [highContrast, setHighContrast] = useState(false);
  const [dataSaver, setDataSaver] = useState(false);
  const [toast, setToast] = useState<{ message: string; kind: "tick" | "cross" } | null>(null);
  const [busy, setBusy] = useState("");
  const [location, setLocation] = useState<FieldLocation>({
    state: "Karnataka",
    district: "Bengaluru",
    lat: 12.9716,
    lon: 77.5946,
  });
  const [daysSheetOpen, setDaysSheetOpen] = useState(false);
  const [mandiSheetOpen, setMandiSheetOpen] = useState(false);
  const [plannerTarget, setPlannerTarget] = useState<{ cropId: string; season: string } | null>(
    null,
  );
  const [soilCard, setSoilCard] = useState<SoilCardValues | null>(null);
  const [soilScanResult, setSoilScanResult] = useState<SoilCardParseResponse | null>(null);
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== "undefined" ? navigator.onLine : true,
  );
  const t = I18N_COPY[locale];

  useEffect(() => {
    const goOnline = () => setIsOnline(true);
    const goOffline = () => setIsOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  const seasonEnum = SEASON_UI_TO_ENUM[answers.season] || "kharif";

  const weatherQuery = useCachedQuery<WeatherResponse>(
    `weather:${location.lat}:${location.lon}`,
    (signal) => fetchWeather(location.lat, location.lon, signal),
    { staleTimeMs: 15 * 60 * 1000 },
  );

  const outlookQuery = useCachedQuery<OutlookResponse>(
    `outlook:${location.lat}:${location.lon}:${seasonEnum}`,
    (signal) => fetchOutlook(location.lat, location.lon, seasonEnum, signal),
    { staleTimeMs: 60 * 60 * 1000 },
  );

  const daysQuery = useCachedQuery<AdvisorDaysResponse>(
    `advisor-days:${location.lat}:${location.lon}:${locale}`,
    (signal) => fetchAdvisorDays(location.lat, location.lon, locale, signal),
    { staleTimeMs: 15 * 60 * 1000 },
  );

  useEffect(() => {
    const o = outlookQuery.data;
    if (o?.status === "ok" && o.rain_level && ENUM_TO_UI.rain[o.rain_level]) {
      const mapped = ENUM_TO_UI.rain[o.rain_level];
      setAnswers((prev) => (prev.rain === mapped ? prev : { ...prev, rain: mapped }));
    }
  }, [outlookQuery.data]);

  const isNoticeDismissed = (lang: Locale) => {
    if (dismissedAiNotice[lang]) return true;
    try {
      return sessionStorage.getItem(`advisior-ai-notice-${lang}`) === "1";
    } catch {
      return false;
    }
  };

  const dismissNotice = (lang: Locale) => {
    try {
      sessionStorage.setItem(`advisior-ai-notice-${lang}`, "1");
    } catch {
      // Ignore storage failures.
    }
    setDismissedAiNotice((prev) => ({ ...prev, [lang]: true }));
  };

  useEffect(() => {
    const timer = window.setTimeout(() => setScreen("language"), 1250);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    localStorage.setItem("crop-advisor-fields", JSON.stringify(fields));
  }, [fields]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [screen]);

  const showToast = (message: string, kind: "tick" | "cross" = "tick") => {
    setToast({ message, kind });
    window.setTimeout(() => setToast(null), 1800);
  };

  const addField = async () => {
    setBusy(t.savingField);
    const soilChoice = answers.soil || t.options.soil[fields.length % 2 ? 1 : 0]?.value || "Red";
    const soilEnum = (SOIL_UI_TO_ENUM[soilChoice] || "red") as SoilType;
    const mappedSeason = seasonEnum as Season;
    const rainEnum = (RAIN_UI_TO_ENUM[answers.rain] || "medium") as RainLevel;
    const waterEnum = (WATER_UI_TO_ENUM[answers.water] || "rainfed") as WaterSource;
    const soilLabel = t.options.soil.find((s) => s.value === soilChoice)?.label || soilChoice;
    const fieldName = `${t.myFields} #${fields.length + 1}`;
    let savedId: number | string = `local_${Date.now()}`;
    try {
      const body = await saveFieldOnServer({
        anonymous_id: getAnonymousId(),
        field_label: fieldName,
        soil: soilEnum,
        season: mappedSeason,
        rain: rainEnum,
        water: waterEnum,
        crop_id: "ragi",
        lat: location.lat,
        lon: location.lon,
      });
      if (body.id) savedId = body.id;
    } catch {
      // Keep local offline record when backend is unreachable.
    } finally {
      const nextField: SavedField = {
        id: savedId,
        name: fieldName,
        soil: soilLabel,
        tone: fields.length % 2 ? "soil-red" : "soil-black",
        result: `${soilLabel} · ${answers.season || "Kharif"}`,
        date: new Date().toLocaleDateString(BCP47_BY_LOCALE[locale] ?? "en-IN"),
        cropId: "ragi",
        season: mappedSeason,
      };
      setFields((current) => [...current, nextField]);
      setBusy("");
      showToast(t.saved);
    }
  };

  const chooseLanguage = (nextLocale: Locale, label: string, color: string) => {
    setFieldColor(color);
    setFlooding(true);
    window.setTimeout(() => {
      setLocale(nextLocale);
      setLanguageLabel(label);
      setScreen("location");
      setFlooding(false);
    }, 450);
  };

  const showAiNotice = !isReviewedLanguage(locale) && !isNoticeDismissed(locale);

  return (
    <main
      className={`app-shell text-size-${textSize} ${highContrast ? "high-contrast" : ""} ${dataSaver ? "data-saver" : ""} ${voiceOn ? "" : "voice-off"}`}
    >
      {showAiNotice && (
        <div className="ai-notice-banner" role="note">
          <span>{t.aiNotice}</span>
          <button onClick={() => dismissNotice(locale)} type="button">
            {t.dismiss}
          </button>
        </div>
      )}
      {screen === "splash" && <Splash locale={locale} />}
      {screen === "language" && <LanguagePicker locale={locale} onChoose={chooseLanguage} />}
      {screen === "location" && (
        <LocationScreen
          listening={listening}
          locale={locale}
          location={location}
          onContinue={() => setScreen("home")}
          setListening={setListening}
          setLocation={setLocation}
        />
      )}
      {screen === "home" && (
        <HomeScreen
          isOnline={isOnline}
          languageLabel={languageLabel}
          locale={locale}
          location={location}
          onFields={() => setScreen("fields")}
          onLanguage={() => setScreen("language")}
          onOpenAsk={() => setScreen("ask")}
          onOpenDays={() => setDaysSheetOpen(true)}
          onOpenMandi={() => setMandiSheetOpen(true)}
          onOpenPlanner={() =>
            setPlannerTarget({
              cropId: "ragi",
              season: seasonEnum,
            })
          }
          onQuestions={() => {
            setQuestionStart(0);
            setScreen("questions");
          }}
          onScan={() => setScreen("scan")}
          onSettings={() => setScreen("settings")}
          outlookData={outlookQuery.data}
          season={answers.season}
          weatherCacheAgeSeconds={weatherQuery.cacheAgeSeconds}
          weatherData={weatherQuery.data}
          weatherFromCache={weatherQuery.fromCache}
          weatherLoading={weatherQuery.isLoading}
          weatherUpdatedAt={weatherQuery.updatedAt}
        />
      )}
      {daysSheetOpen && (
        <AdvisorDaysSheet
          cacheAgeSeconds={daysQuery.cacheAgeSeconds}
          daysData={daysQuery.data}
          fromCache={daysQuery.fromCache}
          locale={locale}
          onClose={() => setDaysSheetOpen(false)}
          updatedAt={daysQuery.updatedAt}
        />
      )}
      {mandiSheetOpen && (
        <MandiSheet locale={locale} location={location} onClose={() => setMandiSheetOpen(false)} />
      )}
      {plannerTarget && (
        <PlannerSheet
          cropId={plannerTarget.cropId}
          locale={locale}
          location={location}
          onClose={() => setPlannerTarget(null)}
          season={plannerTarget.season}
        />
      )}
      {screen === "questions" && (
        <QuestionFlowScreen
          answers={answers}
          locale={locale}
          onBack={() => setScreen("home")}
          onReview={() => setScreen("review")}
          setAnswers={setAnswers}
          startStep={questionStart}
        />
      )}
      {screen === "review" && (
        <AnswerReviewScreen
          answers={answers}
          locale={locale}
          onBack={() => {
            setQuestionStart(3);
            setScreen("questions");
          }}
          onEdit={(step) => {
            setQuestionStart(step);
            setScreen("questions");
          }}
          onSubmit={() => setScreen("results")}
        />
      )}
      {screen === "results" && (
        <ResultsScreen
          answers={answers}
          locale={locale}
          location={location}
          onOpenAsk={() => setScreen("ask")}
          onOpenPlanner={(cid) =>
            setPlannerTarget({
              cropId: cid,
              season: seasonEnum,
            })
          }
          soilCard={soilCard}
        />
      )}
      {screen === "ask" && (
        <AskAdvisorScreen
          locale={locale}
          location={location}
          onBack={() => setScreen("home")}
          season={answers.season}
        />
      )}
      {screen === "scan" && (
        <ScanFlowScreen
          locale={locale}
          onBack={() => setScreen("home")}
          onManual={() => {
            setSoilScanResult(null);
            setScreen("soil-review");
          }}
          onParsed={(payload) => {
            setSoilScanResult(payload);
            setScreen("soil-review");
          }}
        />
      )}
      {screen === "soil-review" && (
        <SoilCardReviewScreen
          initialValues={soilCard}
          locale={locale}
          onBack={() => setScreen("scan")}
          onDone={(values) => {
            setSoilCard(values);
            if (values) showToast(t.saved);
            setScreen("home");
          }}
          parsed={soilScanResult}
        />
      )}
      {screen === "fields" && (
        <MyFieldsScreen
          fields={fields}
          locale={locale}
          onAdd={addField}
          onBack={() => setScreen("home")}
          onCheckIn={(field) => {
            setActiveField(field);
            setScreen("check-in");
          }}
          onOpenPlanner={(cropId, seasonVal) =>
            setPlannerTarget({
              cropId,
              season: seasonVal || seasonEnum,
            })
          }
        />
      )}
      {screen === "check-in" && activeField && (
        <SeasonCheckInScreen
          field={activeField}
          locale={locale}
          onBack={() => setScreen("fields")}
          onSaved={() => {
            setScreen("fields");
          }}
          onSubmit={(answer, note) => {
            setFields((current) =>
              current.map((field) =>
                field.id === activeField.id
                  ? {
                      ...field,
                      checkIn: {
                        answer,
                        note,
                        date: new Date().toLocaleDateString(BCP47_BY_LOCALE[locale] ?? "en-IN"),
                      },
                    }
                  : field,
              ),
            );
            showToast(t.saved);
          }}
        />
      )}
      {screen === "settings" && (
        <SettingsScreen
          dataSaver={dataSaver}
          highContrast={highContrast}
          locale={locale}
          onBack={() => setScreen("home")}
          onClear={() => {
            setFields([]);
            setSoilCard(null);
            showToast(t.cleared);
          }}
          onContrast={() => {
            setHighContrast(!highContrast);
            showToast(t.saved);
          }}
          onDataSaver={() => {
            setDataSaver(!dataSaver);
            showToast(t.saved);
          }}
          onHow={() => setScreen("how-it-works")}
          onLanguage={() => setScreen("language")}
          onStates={() => setScreen("system-states")}
          onTextSize={(value) => {
            setTextSize(value);
            showToast(t.saved);
          }}
          onVoice={() => {
            setVoiceOn(!voiceOn);
            showToast(t.saved);
          }}
          textSize={textSize}
          voiceOn={voiceOn}
        />
      )}
      {screen === "how-it-works" && (
        <HowItWorksScreen locale={locale} onBack={() => setScreen("settings")} />
      )}
      {screen === "system-states" && (
        <SystemStatesScreen
          locale={locale}
          onBack={() => setScreen("settings")}
          onNotify={showToast}
          onOpenFields={() => setScreen("fields")}
          onOpenLocation={() => setScreen("location")}
          onOpenQuestions={() => {
            setQuestionStart(0);
            setScreen("questions");
          }}
          onOpenSoilReview={() => setScreen("soil-review")}
        />
      )}
      {flooding && <div className={`screen-flood ${fieldColor}`} />}
      {toast && <StickerToast kind={toast.kind} message={toast.message} />}
      {busy && <ActionLoading label={busy} safeNote={t.loadingWorkSafe} />}
    </main>
  );
}

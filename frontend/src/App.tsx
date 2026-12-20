import { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import { I18N_COPY, type Locale, ensureLocaleLoaded } from "./i18n";
import { useFeatureFlags } from "./api/useFeatureFlags";
import { loadLocaleFont } from "./utils/loadLocaleFont";
import {
  type AdvisorDaysResponse,
  type OutlookResponse,
  type SoilCardParseResponse,
  type WeatherResponse,
  fetchAdvisorDays,
  fetchOutlook,
  fetchSavedFields,
  fetchWeather,
  postFieldSeasonHistory,
  probeBackendHealth,
  saveFieldOnServer,
} from "./api/client";
import { useCachedQuery } from "./api/useCachedQuery";
import type { SoilTest } from "./api/types";
import {
  type Answers,
  type AskCropContextInput,
  BCP47_BY_LOCALE,
  DEFAULT_CROP_IDS,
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
import { Icon } from "./components/Icons";
import {
  LanguagePicker,
  LocationScreen,
  ServerUnreachableScreen,
  Splash,
} from "./screens/OnboardingScreens";

const HomeScreen = lazy(() =>
  import("./screens/HomeScreen").then((m) => ({ default: m.HomeScreen })),
);
const QuestionFlowScreen = lazy(() =>
  import("./screens/QuestionFlowScreen").then((m) => ({ default: m.QuestionFlowScreen })),
);
const AnswerReviewScreen = lazy(() =>
  import("./screens/QuestionFlowScreen").then((m) => ({ default: m.AnswerReviewScreen })),
);
const ResultsScreen = lazy(() =>
  import("./screens/ResultsScreen").then((m) => ({ default: m.ResultsScreen })),
);
const ScanFlowScreen = lazy(() =>
  import("./screens/SoilCardScreens").then((m) => ({ default: m.ScanFlowScreen })),
);
const SoilCardReviewScreen = lazy(() =>
  import("./screens/SoilCardScreens").then((m) => ({ default: m.SoilCardReviewScreen })),
);
const MyFieldsScreen = lazy(() =>
  import("./screens/FieldsScreens").then((m) => ({ default: m.MyFieldsScreen })),
);
const SeasonCheckInScreen = lazy(() =>
  import("./screens/FieldsScreens").then((m) => ({ default: m.SeasonCheckInScreen })),
);
const AskAdvisorScreen = lazy(() =>
  import("./screens/AskAdvisorScreen").then((m) => ({ default: m.AskAdvisorScreen })),
);
const SettingsScreen = lazy(() =>
  import("./screens/SettingsScreens").then((m) => ({ default: m.SettingsScreen })),
);
const HowItWorksScreen = lazy(() =>
  import("./screens/SettingsScreens").then((m) => ({ default: m.HowItWorksScreen })),
);
const SystemStatesScreen = lazy(() =>
  import("./screens/SettingsScreens").then((m) => ({ default: m.SystemStatesScreen })),
);
import { WhatsAppStickyButton } from "./components/WhatsAppStickyButton";

const DevPlantsScreen = lazy(() =>
  import("./screens/DevPlantsScreen").then((m) => ({ default: m.DevPlantsScreen })),
);
const ExpertReviewScreen = lazy(() =>
  import("./screens/ExpertReviewScreen").then((m) => ({ default: m.ExpertReviewScreen })),
);
const EthicsLimitationsScreen = lazy(() =>
  import("./screens/EthicsLimitationsScreen").then((m) => ({ default: m.EthicsLimitationsScreen })),
);

function isReviewConsoleRoute(): boolean {
  if (typeof window === "undefined") return false;
  return (
    window.location.pathname === "/internal/review" &&
    import.meta.env.VITE_ENABLE_REVIEW_CONSOLE === "1"
  );
}

function isDevPlantsRoute(): boolean {
  if (typeof window === "undefined") return false;
  if (window.location.pathname !== "/dev/plants") return false;
  return (
    import.meta.env.DEV ||
    import.meta.env.VITE_ENABLE_DEV_ROUTES === "1" ||
    window.location.hostname === "127.0.0.1" ||
    window.location.hostname === "localhost"
  );
}
const AdvisorDaysSheet = lazy(() =>
  import("./components/FieldSheets").then((m) => ({ default: m.AdvisorDaysSheet })),
);
const MandiSheet = lazy(() =>
  import("./components/FieldSheets").then((m) => ({ default: m.MandiSheet })),
);
const PlannerSheet = lazy(() =>
  import("./components/FieldSheets").then((m) => ({ default: m.PlannerSheet })),
);

type NavHistoryState = {
  advisiorScreen: Screen;
  questionStep?: number;
  scrollY?: number;
};

export default function App() {
  const { isEnabled: isFlagEnabled } = useFeatureFlags();
  const devPlantsInitial = isDevPlantsRoute();
  const reviewConsoleInitial = isReviewConsoleRoute();
  const [screen, setScreen] = useState<Screen>(
    devPlantsInitial ? "dev-plants" : reviewConsoleInitial ? "internal-review" : "language",
  );
  const [offlineMode, setOfflineMode] = useState(false);
  const [retryingServer, setRetryingServer] = useState(false);
  const [locale, setLocale] = useState<Locale>("en");
  const [languageLabel, setLanguageLabel] = useState("English");
  const [fieldColor, setFieldColor] = useState("marigold");
  const [flooding, setFlooding] = useState(false);
  const [listening, setListening] = useState(false);
  const [questionStart, setQuestionStart] = useState(0);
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
  const [dataSaver, setDataSaver] = useState<boolean>(() => {
    const conn = (navigator as unknown as { connection?: { saveData?: boolean } }).connection;
    return Boolean(conn?.saveData);
  });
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
  const [soilTest, setSoilTest] = useState<SoilTest | null>(null);
  const [cardRecommendations, setCardRecommendations] = useState<string[]>([]);
  const [soilScanResult, setSoilScanResult] = useState<SoilCardParseResponse | null>(null);
  const [askContext, setAskContext] = useState<AskCropContextInput | null>(null);
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== "undefined" ? navigator.onLine : true,
  );
  const [liveAnnouncement, setLiveAnnouncement] = useState("");
  const t = I18N_COPY[locale];

  const isPoppingRef = useRef(false);
  const mainRef = useRef<HTMLElement | null>(null);
  const startupStartedRef = useRef(false);

  const navigate = useCallback(
    (nextScreen: Screen, stepOverride?: number, replace = false) => {
      if (typeof window !== "undefined") {
        const currentState = (window.history.state as NavHistoryState | null) ?? {
          advisiorScreen: screen,
        };
        if (!replace) {
          window.history.replaceState(
            { ...currentState, scrollY: window.scrollY },
            "",
            window.location.href,
          );
          const nextState: NavHistoryState = {
            advisiorScreen: nextScreen,
            questionStep: stepOverride,
            scrollY: 0,
          };
          window.history.pushState(nextState, "", window.location.href);
        } else {
          window.history.replaceState(
            { advisiorScreen: nextScreen, questionStep: stepOverride, scrollY: 0 },
            "",
            window.location.href,
          );
        }
      }
      if (typeof stepOverride === "number") {
        setQuestionStart(stepOverride);
      }
      setScreen(nextScreen);
    },
    [screen],
  );

  // History popstate for Android hardware Back and iOS swipe-back
  useEffect(() => {
    const onPopState = (ev: PopStateEvent) => {
      const state = ev.state as NavHistoryState | null;
      if (!state?.advisiorScreen) return;
      isPoppingRef.current = true;
      if (typeof state.questionStep === "number") {
        setQuestionStart(state.questionStep);
      }
      setDaysSheetOpen(false);
      setMandiSheetOpen(false);
      setPlannerTarget(null);
      setScreen(state.advisiorScreen);
      const restoreY = state.scrollY ?? 0;
      window.requestAnimationFrame(() => {
        window.scrollTo(0, restoreY);
        isPoppingRef.current = false;
      });
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  // Scroll restoration / reset + focus management onto new screen heading
  useEffect(() => {
    if (!isPoppingRef.current) {
      window.scrollTo(0, 0);
    }
    if (screen === "splash") return;
    const raf = window.requestAnimationFrame(() => {
      const container = mainRef.current;
      if (!container) return;
      const heading = container.querySelector<HTMLElement>(
        "section h1, section .inner-header-title, section .scan-topbar-title",
      );
      if (heading) {
        if (!heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
        heading.focus({ preventScroll: true });
        setLiveAnnouncement(heading.textContent || "");
      }
    });
    return () => window.cancelAnimationFrame(raf);
  }, [screen]);

  // visualViewport keyboard overlap clearance
  useEffect(() => {
    const vv = window.visualViewport;
    if (!vv) return;
    const updateKeyboardInset = () => {
      const inset = Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop));
      document.documentElement.style.setProperty("--kb-inset", `${inset}px`);
    };
    const onFocusIn = (ev: FocusEvent) => {
      const target = ev.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) {
        window.setTimeout(() => {
          target.scrollIntoView({ block: "center", behavior: "smooth" });
        }, 120);
      }
    };
    updateKeyboardInset();
    vv.addEventListener("resize", updateKeyboardInset);
    vv.addEventListener("scroll", updateKeyboardInset);
    window.addEventListener("focusin", onFocusIn);
    return () => {
      vv.removeEventListener("resize", updateKeyboardInset);
      vv.removeEventListener("scroll", updateKeyboardInset);
      window.removeEventListener("focusin", onFocusIn);
    };
  }, []);

  // Network connectivity listener & auto Data-Saver sync
  useEffect(() => {
    const goOnline = () => {
      setIsOnline(true);
    };
    const goOffline = () => {
      setIsOnline(false);
    };
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  // Startup health probe replacing any artificial splash delay
  const runStartupCheck = useCallback(
    async (signal?: AbortSignal) => {
      if (!navigator.onLine) {
        setOfflineMode(true);
        navigate("language", undefined, true);
        return;
      }
      const ok = await probeBackendHealth(signal);
      if (signal?.aborted) return;
      if (ok) {
        setOfflineMode(false);
        navigate("language", undefined, true);
      } else {
        navigate("server-unreachable", undefined, true);
      }
    },
    [navigate],
  );

  useEffect(() => {
    if (devPlantsInitial) return;
    if (startupStartedRef.current) return;
    startupStartedRef.current = true;
    const controller = new AbortController();
    void runStartupCheck(controller.signal);
    return () => controller.abort();
  }, [devPlantsInitial, runStartupCheck]);

  const retryServerCheck = async () => {
    setRetryingServer(true);
    const ok = await probeBackendHealth();
    setRetryingServer(false);
    if (ok) {
      setOfflineMode(false);
      navigate("language", undefined, true);
    }
  };

  const seasonEnum = SEASON_UI_TO_ENUM[answers.season] || "kharif";
  const allowLiveBackgroundQueries =
    screen === "home" ||
    screen === "questions" ||
    screen === "review" ||
    screen === "results" ||
    screen === "fields";

  useEffect(() => {
    void loadLocaleFont(locale);
  }, [locale]);

  useEffect(() => {
    if (screen === "questions" || screen === "review") {
      void import("./screens/ResultsScreen");
    }
  }, [screen]);

  const weatherQuery = useCachedQuery<WeatherResponse>(
    allowLiveBackgroundQueries ? `weather:${location.lat}:${location.lon}` : null,
    (signal) => fetchWeather(location.lat, location.lon, signal),
    { staleTimeMs: 15 * 60 * 1000, revalidateOnMount: !offlineMode && isOnline },
  );

  const outlookQuery = useCachedQuery<OutlookResponse>(
    allowLiveBackgroundQueries ? `outlook:${location.lat}:${location.lon}:${seasonEnum}` : null,
    (signal) => fetchOutlook(location.lat, location.lon, seasonEnum, signal),
    { staleTimeMs: 60 * 60 * 1000, revalidateOnMount: !offlineMode && isOnline },
  );

  const daysQuery = useCachedQuery<AdvisorDaysResponse>(
    allowLiveBackgroundQueries ? `advisor-days:${location.lat}:${location.lon}:${locale}` : null,
    (signal) => fetchAdvisorDays(location.lat, location.lon, locale, signal),
    { staleTimeMs: 15 * 60 * 1000, revalidateOnMount: !offlineMode && isOnline },
  );

  useEffect(() => {
    const o = outlookQuery.data;
    if (o?.status === "ok" && o.rain_level && ENUM_TO_UI.rain[o.rain_level]) {
      const mapped = ENUM_TO_UI.rain[o.rain_level];
      setAnswers((prev) => (prev.rain === mapped ? prev : { ...prev, rain: mapped }));
    }
  }, [outlookQuery.data]);

  const effectiveOffline = offlineMode || !isOnline;

  useEffect(() => {
    localStorage.setItem("crop-advisor-fields", JSON.stringify(fields));
  }, [fields]);

  const showToast = (message: string, kind: "tick" | "cross" = "tick") => {
    setToast({ message, kind });
    window.setTimeout(() => setToast(null), 1800);
  };

  const defaultCropId = DEFAULT_CROP_IDS[0] || "tur";

  const createRealField = async (draft: {
    name: string;
    answers: Answers;
    cropId: string;
    cropLabel: string;
    cropTone: string;
    sowingDate?: string | null;
    soilTest?: SoilTest | null;
  }) => {
    setBusy(t.savingField);
    const soilChoice = draft.answers.soil || "Black / Regur";
    const soilEnum = (SOIL_UI_TO_ENUM[soilChoice] || "black") as SoilType;
    const mappedSeason = (SEASON_UI_TO_ENUM[draft.answers.season] || seasonEnum) as Season;
    const rainEnum = (RAIN_UI_TO_ENUM[draft.answers.rain] || "medium") as RainLevel;
    const waterEnum = (WATER_UI_TO_ENUM[draft.answers.water] || "rainfed") as WaterSource;
    const soilLabel = t.options.soil.find((s) => s.value === soilChoice)?.label || soilChoice;
    const seasonLabel =
      t.options.season.find((s) => s.value === draft.answers.season)?.label ||
      draft.answers.season ||
      "Kharif";
    let savedId: number | string = `local_${Date.now()}`;
    try {
      if (!offlineMode && isOnline) {
        const body = await saveFieldOnServer({
          anonymous_id: getAnonymousId(),
          field_label: draft.name,
          soil: soilEnum,
          season: mappedSeason,
          rain: rainEnum,
          water: waterEnum,
          crop_id: draft.cropId,
          lat: location.lat,
          lon: location.lon,
          sowing_date: draft.sowingDate ?? undefined,
          soil_test: draft.soilTest ?? undefined,
        });
        if (body.id) savedId = body.id;
      }
    } catch {
      // Keep local offline record when backend is unreachable.
    } finally {
      const nextField: SavedField = {
        id: savedId,
        name: draft.name,
        soil: soilLabel,
        tone: draft.cropTone || `soil-${soilEnum}`,
        result: `${draft.cropLabel} · ${seasonLabel}`,
        date: new Date().toLocaleDateString(BCP47_BY_LOCALE[locale] ?? "en-IN"),
        cropId: draft.cropId,
        season: mappedSeason,
        sowingDate: draft.sowingDate ?? null,
        soilTest: draft.soilTest ?? null,
      };
      setFields((current) => [...current, nextField]);
      setBusy("");
      showToast(t.saved);
    }
  };

  useEffect(() => {
    if (offlineMode || !isOnline) return;
    const ac = new AbortController();
    fetchSavedFields(getAnonymousId(), ac.signal)
      .then((rows) => {
        if (ac.signal.aborted || !rows?.length) return;
        setFields((current) => {
          if (current.length > 0) return current;
          return rows.map((row) => ({
            id: row.id,
            name: row.field_label,
            soil: ENUM_TO_UI.soil[row.soil] || row.soil,
            tone: `soil-${row.soil}`,
            result: `${row.crop_id || row.soil} · ${ENUM_TO_UI.season[row.season] || row.season}`,
            date: new Date(row.created_at).toLocaleDateString(BCP47_BY_LOCALE[locale] ?? "en-IN"),
            cropId: row.crop_id || undefined,
            season: row.season,
            sowingDate: row.sowing_date ?? null,
            stageOverride: row.stage_override ?? null,
            soilTest: row.soil_test ?? null,
          }));
        });
      })
      .catch(() => undefined);
    return () => ac.abort();
  }, [offlineMode, isOnline, locale]);

  const chooseLanguage = async (nextLocale: Locale, label: string, color: string) => {
    setFieldColor(color);
    setFlooding(true);
    await ensureLocaleLoaded(nextLocale);
    setLocale(nextLocale);
    setLanguageLabel(label);
    navigate("location");
  };

  return (
    <main
      className={`app-shell text-size-${textSize} ${highContrast ? "high-contrast" : ""} ${dataSaver ? "data-saver" : ""} ${voiceOn ? "" : "voice-off"}`}
      ref={mainRef}
    >
      <div aria-live="polite" className="sr-only">
        {liveAnnouncement}
      </div>
      {import.meta.env.DEV && (
        <span aria-label="Development build" className="dev-build-badge" data-testid="dev-badge">
          DEV
        </span>
      )}
      {screen === "splash" && <Splash locale={locale} />}
      {screen === "server-unreachable" && (
        <ServerUnreachableScreen
          locale={locale}
          onContinueOffline={() => {
            setOfflineMode(true);
            navigate("language", undefined, true);
          }}
          onRetry={() => void retryServerCheck()}
          retrying={retryingServer}
        />
      )}
      {screen === "language" && <LanguagePicker locale={locale} onChoose={chooseLanguage} />}
      {screen === "location" && (
        <LocationScreen
          listening={listening}
          locale={locale}
          location={location}
          onContinue={() => navigate("home")}
          setListening={setListening}
          setLocation={setLocation}
        />
      )}
      <Suspense fallback={<ActionLoading label={t.working} safeNote={t.loadingWorkSafe} />}>
        {screen === "home" && (
          <HomeScreen
            fields={fields}
            isOnline={!effectiveOffline}
            languageLabel={languageLabel}
            locale={locale}
            location={location}
            onFieldUpdate={(fid, patch) => {
              setFields((current) =>
                current.map((f) => (f.id === fid ? { ...f, ...patch } : f)),
              );
            }}
            onFields={() => navigate("fields")}
            onLanguage={() => navigate("language")}
            onOpenAsk={() => {
              setAskContext(null);
              navigate("ask");
            }}
            onOpenCheckIn={(field) => {
              setActiveField(field);
              navigate("check-in");
            }}
            onOpenDays={() => setDaysSheetOpen(true)}
            onOpenMandi={() => setMandiSheetOpen(true)}
            onOpenPlanner={() =>
              setPlannerTarget({
                cropId: defaultCropId,
                season: seasonEnum,
              })
            }
            onQuestions={() => navigate("questions", -1)}
            onScan={() => navigate("scan")}
            onSettings={() => navigate("settings")}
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
          <MandiSheet
            initialCommodity={defaultCropId}
            locale={locale}
            location={location}
            onClose={() => setMandiSheetOpen(false)}
          />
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
            location={location}
            onBack={() => navigate("home")}
            onReview={() => navigate("review")}
            onStepChange={(nextStep) => {
              window.history.pushState(
                { advisiorScreen: "questions", questionStep: nextStep, scrollY: 0 },
                "",
                window.location.href,
              );
              setQuestionStart(nextStep);
            }}
            setAnswers={setAnswers}
            setCardRecommendations={setCardRecommendations}
            setSoilTest={setSoilTest}
            soilTest={soilTest}
            cardRecommendations={cardRecommendations}
            startStep={questionStart}
          />
        )}
        {screen === "review" && (
          <AnswerReviewScreen
            answers={answers}
            locale={locale}
            onBack={() => navigate("questions", 3)}
            onEdit={(step) => navigate("questions", step)}
            onSubmit={() => navigate("results")}
            setSoilTest={(test) => {
              setSoilTest(test);
              if (!test) setCardRecommendations([]);
            }}
            soilTest={soilTest}
          />
        )}
        {screen === "results" && (
          <ResultsScreen
            answers={answers}
            cardRecommendations={cardRecommendations}
            dataSaver={dataSaver}
            daysData={daysQuery.data}
            locale={locale}
            location={location}
            offlineMode={effectiveOffline}
            onBack={() => navigate("review")}
            onOpenAsk={(ctx) => {
              setAskContext(ctx ?? null);
              navigate("ask");
            }}
            onOpenPlanner={(cid) =>
              setPlannerTarget({
                cropId: cid,
                season: seasonEnum,
              })
            }
            onOpenScan={() => navigate("scan")}
            onSaveToFields={(crop) =>
              createRealField({
                name: `${location.district} · ${crop.local[locale] || crop.name}`,
                answers,
                cropId: crop.name.toLowerCase(),
                cropLabel: crop.local[locale] || crop.name,
                cropTone: `soil-${SOIL_UI_TO_ENUM[answers.soil] || "black"}`,
                soilTest,
              })
            }
            soilCard={soilCard}
            soilTest={soilTest}
            weatherData={weatherQuery.data}
            weatherFromCache={weatherQuery.fromCache}
            weatherUpdatedAt={weatherQuery.updatedAt}
          />
        )}
        {screen === "ask" && (
          <AskAdvisorScreen
            cropContext={askContext}
            locale={locale}
            location={location}
            onBack={() => navigate(askContext ? "results" : "home")}
            onClearContext={() => setAskContext(null)}
            season={answers.season}
          />
        )}
        {screen === "scan" && (
          <ScanFlowScreen
            locale={locale}
            onBack={() => navigate("home")}
            onManual={() => {
              setSoilScanResult(null);
              navigate("soil-review");
            }}
            onParsed={(payload) => {
              setSoilScanResult(payload);
              navigate("soil-review");
            }}
          />
        )}
        {screen === "soil-review" && (
          <SoilCardReviewScreen
            initialValues={soilCard}
            locale={locale}
            onBack={() => navigate("scan")}
            onDone={(values) => {
              setSoilCard(values);
              if (values) showToast(t.saved);
              navigate("home");
            }}
            parsed={soilScanResult}
          />
        )}
        {screen === "fields" && (
          <MyFieldsScreen
            defaultAnswers={answers}
            fields={fields}
            locale={locale}
            offlineMode={effectiveOffline}
            onBack={() => navigate("home")}
            onCheckIn={(field) => {
              setActiveField(field);
              navigate("check-in");
            }}
            onCreateField={createRealField}
            onOpenPlanner={(cropId, seasonVal) =>
              setPlannerTarget({
                cropId,
                season: seasonVal || seasonEnum,
              })
            }
            soilCard={soilCard}
            soilTest={soilTest}
          />
        )}
        {screen === "check-in" && activeField && (
          <SeasonCheckInScreen
            field={activeField}
            locale={locale}
            onBack={() => navigate("fields")}
            onSaved={() => {
              navigate("fields");
            }}
            onSubmit={(answer, note) => {
              const lower = answer.toLowerCase();
              const outcomeRating: "good" | "average" | "poor" =
                lower.includes("great") || lower.includes("good") || lower.includes("ಉತ್ತಮ") || lower.includes("अच्छा")
                  ? "good"
                  : lower.includes("bad") || lower.includes("poor") || lower.includes("ಕಷ್ಟ") || lower.includes("खराब")
                    ? "poor"
                    : "average";
              const todayIso = new Date().toISOString().slice(0, 10);
              const histEntry = {
                id: `hist_${Date.now()}`,
                cropId: activeField.cropId || "ragi",
                season: activeField.season || seasonEnum,
                outcomeRating,
                harvestDate: todayIso,
                notesShort: note.slice(0, 240),
                createdAt: new Date().toISOString(),
              };
              if (!effectiveOffline && !String(activeField.id).startsWith("local_")) {
                void postFieldSeasonHistory(String(activeField.id), {
                  anonymous_id: getAnonymousId(),
                  crop_id: histEntry.cropId,
                  season: (histEntry.season as Season) || "kharif",
                  sowing_date: activeField.sowingDate ?? null,
                  harvest_date: todayIso,
                  outcome_rating: outcomeRating,
                  notes_short: histEntry.notesShort,
                }).catch(() => undefined);
              }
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
                        pastSeasons: [histEntry, ...(field.pastSeasons ?? [])],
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
            onBack={() => navigate("home")}
            onClear={() => {
              setFields([]);
              setSoilCard(null);
              setSoilTest(null);
              setCardRecommendations([]);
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
            onHow={() => navigate("how-it-works")}
            onLanguage={() => navigate("language")}
            onStates={() => navigate("system-states")}
            onEthics={() => navigate("ethics")}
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
          <HowItWorksScreen locale={locale} onBack={() => navigate("settings")} />
        )}
        {screen === "ethics" && (
          <EthicsLimitationsScreen locale={locale} onBack={() => navigate("settings")} />
        )}
        {screen === "system-states" && (
          <SystemStatesScreen
            locale={locale}
            onBack={() => navigate("settings")}
            onNotify={showToast}
            onOpenFields={() => navigate("fields")}
            onOpenLocation={() => navigate("location")}
            onOpenQuestions={() => navigate("questions", 0)}
            onOpenSoilReview={() => navigate("soil-review")}
          />
        )}
        {screen === "dev-plants" && isDevPlantsRoute() && (
          <DevPlantsScreen
            locale={locale}
            onBack={() => {
              window.history.replaceState(null, "", "/");
              navigate("language", undefined, true);
            }}
          />
        )}
        {screen === "internal-review" && isReviewConsoleRoute() && (
          <ExpertReviewScreen
            onBack={() => {
              window.history.replaceState(null, "", "/");
              navigate("language", undefined, true);
            }}
          />
        )}
      </Suspense>
      {isFlagEnabled("whatsapp_webhook") &&
        (screen === "home" ||
          screen === "results" ||
          screen === "fields" ||
          screen === "settings") && <WhatsAppStickyButton enabled locale={locale} />}
      {flooding && (
        <div className={`screen-flood ${fieldColor}`} onAnimationEnd={() => setFlooding(false)} />
      )}
      {toast && <StickerToast kind={toast.kind} message={toast.message} />}
      {busy && <ActionLoading label={busy} safeNote={t.loadingWorkSafe} />}
    </main>
  );
}

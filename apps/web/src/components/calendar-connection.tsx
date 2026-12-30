/**
 * The Apple Calendar connection (phase 3a): enter Apple ID + app-specific
 * password, discover the account's calendars, pick one, save. The password is
 * stored encrypted server-side and never returned; the sync button itself is
 * phase 3b. Error codes from the API are mapped to localized messages.
 */

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  calendarConnectionQuery,
  useDeleteCalendarConnection,
  useDiscoverCalendars,
  useSaveCalendarConnection,
  useSyncCalendar,
} from "@/api/queries";
import type { CalendarInfoOut, SyncReportOut } from "@/api/queries";
import { ErrorNote, Field, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";
import type { MessageKey } from "@/i18n/dictionaries";

const errorKeyByCode: Record<string, MessageKey> = {
  invalid_credentials: "errors.invalidCredentials",
  connection_failed: "errors.connectionFailed",
  discovery_failed: "errors.discoveryFailed",
  no_calendars: "errors.noCalendars",
  credential_key_missing: "errors.credentialKeyMissing",
  no_connection: "errors.noConnection",
};

export const CalendarConnection = () => {
  const t = useT();
  const connection = useQuery(calendarConnectionQuery);
  const discover = useDiscoverCalendars();
  const save = useSaveCalendarConnection();
  const disconnect = useDeleteCalendarConnection();
  const sync = useSyncCalendar();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [calendars, setCalendars] = useState<CalendarInfoOut[] | null>(null);
  const [selectedUrl, setSelectedUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<SyncReportOut | null>(null);

  const errorText = (cause: unknown): string => {
    const code = cause instanceof Error ? cause.message : "";
    return t(errorKeyByCode[code] ?? "errors.saveFailed");
  };

  const findCalendars = async () => {
    if (username.trim() === "" || password === "") {
      return;
    }
    setError(null);
    setCalendars(null);
    setSelectedUrl("");
    try {
      const found = await discover.mutateAsync({ username: username.trim(), password });
      setCalendars(found);
      if (found.length === 1) {
        setSelectedUrl(found[0]?.url ?? "");
      }
    } catch (cause) {
      setError(errorText(cause));
    }
  };

  const saveConnection = async () => {
    const chosen = calendars?.find((calendar) => calendar.url === selectedUrl);
    if (chosen === undefined) {
      setError(t("calendar.discoverFirst"));
      return;
    }
    setError(null);
    try {
      await save.mutateAsync({
        username: username.trim(),
        password,
        calendar_url: chosen.url,
        calendar_displayname: chosen.displayname,
      });
      setPassword("");
      setCalendars(null);
      setSelectedUrl("");
    } catch (cause) {
      setError(errorText(cause));
    }
  };

  const removeConnection = async () => {
    setError(null);
    try {
      await disconnect.mutateAsync();
    } catch (cause) {
      setError(errorText(cause));
    }
  };

  // Phase 3b: push scheduled tasks to the connected calendar. The client sends
  // its JS getTimezoneOffset() so all-day plannings land on the local day.
  const runSync = async () => {
    setError(null);
    setReport(null);
    try {
      setReport(await sync.mutateAsync(new Date().getTimezoneOffset()));
    } catch (cause) {
      setError(errorText(cause));
    }
  };

  if (connection.isPending) {
    return <p className="text-sm text-gray-400">{t("common.loading")}</p>;
  }

  if (connection.data?.configured === true) {
    return (
      <div className="flex flex-col gap-3">
        {error !== null && <ErrorNote message={error} />}
        <p className="text-sm text-gray-600 dark:text-gray-300">
          {t("calendar.connectedAs")} {connection.data.username} ·{" "}
          {connection.data.calendar_displayname !== null && connection.data.calendar_displayname !== ""
            ? connection.data.calendar_displayname
            : connection.data.calendar_url}
        </p>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={buttonClass}
            disabled={sync.isPending}
            onClick={() => void runSync()}
          >
            {sync.isPending ? t("calendar.syncRunning") : t("calendar.syncNow")}
          </button>
          <button
            type="button"
            className={secondaryButtonClass}
            disabled={disconnect.isPending}
            onClick={() => void removeConnection()}
          >
            {t("calendar.disconnect")}
          </button>
        </div>
        {report !== null && (
          <div className="rounded-md bg-gray-50 p-3 text-sm dark:bg-gray-800">
            <p className="font-medium text-gray-800 dark:text-gray-100">{t("calendar.syncResult")}</p>
            <p className="mt-1 text-gray-600 dark:text-gray-300">
              {report.created} {t("calendar.syncCreated")} · {report.updated}{" "}
              {t("calendar.syncUpdated")} · {report.unchanged} {t("calendar.syncUnchanged")} ·{" "}
              {report.deleted} {t("calendar.syncDeleted")} · {report.failed} {t("calendar.syncFailed")}
            </p>
            {report.errors.length > 0 && (
              <ul className="mt-1 text-xs text-red-600 dark:text-red-400">
                {report.errors.map((syncError) => (
                  <li key={syncError.task_id ?? syncError.title}>
                    {syncError.title} ({syncError.code})
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {error !== null && <ErrorNote message={error} />}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Field label={t("calendar.appleId")}>
          <input
            className={inputClass}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
          />
        </Field>
        <Field label={t("calendar.password")}>
          <input
            type="password"
            className={inputClass}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
          />
        </Field>
      </div>
      <p className="text-xs text-gray-400">{t("calendar.passwordHint")}</p>
      <div>
        <button
          type="button"
          className={secondaryButtonClass}
          disabled={discover.isPending || username.trim() === "" || password === ""}
          onClick={() => void findCalendars()}
        >
          {t("calendar.discover")}
        </button>
      </div>

      {calendars !== null && calendars.length === 0 && (
        <p className="text-sm text-gray-400">{t("calendar.noCalendars")}</p>
      )}
      {calendars !== null && calendars.length > 0 && (
        <div className="flex flex-col gap-2">
          <p className="text-sm font-medium text-gray-700 dark:text-gray-300">
            {t("calendar.chooseCalendar")}
          </p>
          {calendars.map((calendar) => (
            <label
              key={calendar.url}
              className={`flex cursor-pointer items-center gap-2 rounded-lg border px-4 py-2 ${
                selectedUrl === calendar.url
                  ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950"
                  : "border-gray-300 dark:border-gray-600"
              }`}
            >
              <input
                type="radio"
                name="calendar"
                value={calendar.url}
                checked={selectedUrl === calendar.url}
                onChange={() => setSelectedUrl(calendar.url)}
                className="accent-indigo-600"
              />
              <span className="text-sm">
                {calendar.displayname !== "" ? calendar.displayname : calendar.url}
              </span>
            </label>
          ))}
          <div>
            <button
              type="button"
              className={buttonClass}
              disabled={save.isPending || selectedUrl === ""}
              onClick={() => void saveConnection()}
            >
              {t("calendar.saveConnection")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

/** Small shared UI pieces: modal, form field, error note, badges. Tailwind 4 classes. */

import { useEffect } from "react";
import type { ReactNode } from "react";

import { useT } from "@/i18n/locale";

export const inputClass =
  "w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 placeholder-gray-400 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100";

export const buttonClass =
  "rounded-md bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50";

export const secondaryButtonClass =
  "rounded-md border border-gray-300 px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-200 dark:hover:bg-gray-800";

export const dangerButtonClass =
  "rounded-md border border-red-300 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50 dark:border-red-800 dark:text-red-300 dark:hover:bg-red-950";

export const Field = ({ label, children }: { label: string; children: ReactNode }) => (
  <label className="block">
    <span className="mb-1 block text-sm font-medium text-gray-700 dark:text-gray-300">{label}</span>
    {children}
  </label>
);

export const ErrorNote = ({ message, onRetry }: { message: string; onRetry?: () => void }) => {
  const t = useT();
  return (
    <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
      <p>{message}</p>
      {onRetry !== undefined && (
        <button type="button" className="mt-2 underline" onClick={onRetry}>
          {t("errors.retry")}
        </button>
      )}
    </div>
  );
};

export const Modal = ({
  title,
  onClose,
  children,
  wide = false,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) => {
  const t = useT();

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4 sm:p-8"
      onClick={onClose}
      role="presentation"
    >
      <div
        className={`my-8 w-full ${wide ? "max-w-3xl" : "max-w-lg"} rounded-lg bg-white p-6 shadow-xl dark:bg-gray-900`}
        onClick={(event) => event.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-800"
            aria-label={t("common.close")}
          >
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
};

export const Badge = ({ color, children }: { color?: string | null; children: ReactNode }) => (
  <span
    className="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium text-white"
    style={{ backgroundColor: color ?? "#6b7280" }}
  >
    {children}
  </span>
);

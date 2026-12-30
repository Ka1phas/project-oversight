/**
 * A styled backup-file picker for the data import: hidden native input + app
 * button + translated status text, the same pattern as the ImagePicker
 * (issue #16), so the native browser chrome («Choose File») never shows.
 */

import { useRef } from "react";

import { secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";

export const ImportButton = ({
  fileName,
  disabled = false,
  onFileChosen,
}: {
  /** Name of the chosen file; null shows the translated «none» text. */
  fileName: string | null;
  disabled?: boolean;
  onFileChosen: (file: File | undefined) => void;
}) => {
  const t = useT();
  const inputRef = useRef<HTMLInputElement>(null);

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept="application/json,.json"
        disabled={disabled}
        className="hidden"
        aria-label={t("settings.import")}
        onChange={(event) => {
          onFileChosen(event.target.files?.[0]);
          // Reset so picking the same file again still fires onChange.
          event.target.value = "";
        }}
      />
      <button
        type="button"
        className={secondaryButtonClass}
        disabled={disabled}
        onClick={() => inputRef.current?.click()}
      >
        {t("settings.importChooseFile")}
      </button>
      <span className="text-sm text-gray-600 dark:text-gray-300">
        {fileName ?? t("settings.noFileChosen")}
      </span>
    </>
  );
};

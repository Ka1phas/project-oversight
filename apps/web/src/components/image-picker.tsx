/**
 * A styled image file picker: hidden native input + app button + translated
 * status text. The native browser chrome («Choose File» / «No file selected»)
 * is never shown, so the control follows the app design and the active locale
 * (issue #16).
 */

import { useRef } from "react";

import { secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";

export const ImagePicker = ({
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
        accept="image/jpeg,image/png,image/webp"
        disabled={disabled}
        className="hidden"
        aria-label={t("projects.image")}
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
        {t("projects.chooseImage")}
      </button>
      <span className="text-sm text-gray-600 dark:text-gray-300">
        {fileName ?? t("projects.noImageChosen")}
      </span>
    </>
  );
};

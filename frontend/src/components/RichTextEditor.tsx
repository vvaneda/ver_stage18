import { useEffect, useRef } from "react";

type RichTextEditorProps = {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
};

function runCommand(command: string, value?: string) {
  document.execCommand(command, false, value);
}

const FONT_OPTIONS = [
  { label: "Arial", value: "Arial, sans-serif" },
  { label: "Verdana", value: "Verdana, sans-serif" },
  { label: "Georgia", value: "Georgia, serif" },
  { label: "Trebuchet MS", value: "'Trebuchet MS', sans-serif" },
  { label: "Courier New", value: "'Courier New', monospace" },
];

const FONT_SIZE_OPTIONS = [
  { label: "12", value: "2" },
  { label: "14", value: "3" },
  { label: "18", value: "4" },
  { label: "24", value: "5" },
  { label: "32", value: "6" },
];

export default function RichTextEditor({ value, onChange, placeholder }: RichTextEditorProps) {
  const editorRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!editorRef.current) {
      return;
    }

    if (editorRef.current.innerHTML !== value) {
      editorRef.current.innerHTML = value;
    }
  }, [value]);

  const applyLink = () => {
    const url = window.prompt("Введите URL ссылки");
    if (!url) {
      return;
    }
    runCommand("createLink", url);
  };

  return (
    <div className="rounded-lg border border-slate-300">
      <div className="flex flex-wrap gap-1 border-b border-slate-200 p-2">
        <button type="button" onClick={() => runCommand("bold")} className="rounded border px-2 py-1 text-xs font-bold">B</button>
        <button type="button" onClick={() => runCommand("italic")} className="rounded border px-2 py-1 text-xs italic">I</button>
        <button type="button" onClick={() => runCommand("underline")} className="rounded border px-2 py-1 text-xs underline">U</button>
        <button type="button" onClick={() => runCommand("insertUnorderedList")} className="rounded border px-2 py-1 text-xs">• Список</button>
        <button type="button" onClick={applyLink} className="rounded border px-2 py-1 text-xs">Ссылка</button>
        <button type="button" onClick={() => runCommand("justifyLeft")} className="rounded border px-2 py-1 text-xs">⟸</button>
        <button type="button" onClick={() => runCommand("justifyCenter")} className="rounded border px-2 py-1 text-xs">≡</button>
        <button type="button" onClick={() => runCommand("justifyRight")} className="rounded border px-2 py-1 text-xs">⟹</button>
        <button type="button" onClick={() => runCommand("indent")} className="rounded border px-2 py-1 text-xs">Отступ +</button>
        <button type="button" onClick={() => runCommand("outdent")} className="rounded border px-2 py-1 text-xs">Отступ -</button>
        <button type="button" onClick={() => runCommand("formatBlock", "p")} className="rounded border px-2 py-1 text-xs">Абзац</button>
        <select
          aria-label="Шрифт"
          defaultValue=""
          onChange={(event) => {
            if (event.target.value) {
              runCommand("fontName", event.target.value);
              event.currentTarget.value = "";
            }
          }}
          className="rounded border px-2 py-1 text-xs"
        >
          <option value="">Шрифт</option>
          {FONT_OPTIONS.map((font) => (
            <option key={font.label} value={font.value}>
              {font.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Размер шрифта"
          defaultValue=""
          onChange={(event) => {
            if (event.target.value) {
              runCommand("fontSize", event.target.value);
              event.currentTarget.value = "";
            }
          }}
          className="rounded border px-2 py-1 text-xs"
        >
          <option value="">Размер</option>
          {FONT_SIZE_OPTIONS.map((size) => (
            <option key={size.label} value={size.value}>
              {size.label}px
            </option>
          ))}
        </select>
      </div>

      <div
        ref={editorRef}
        contentEditable
        onInput={(event) => onChange((event.target as HTMLDivElement).innerHTML)}
        className="min-h-24 p-3 text-sm outline-none"
        data-placeholder={placeholder ?? "Введите текст"}
        suppressContentEditableWarning
      />
    </div>
  );
}

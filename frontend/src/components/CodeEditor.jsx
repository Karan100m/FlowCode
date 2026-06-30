import Editor from "@monaco-editor/react";
import { useEffect, useRef } from "react";

export default function CodeEditor({ language, value, onChange, activeLine }) {
  const editorRef = useRef(null);
  const monacoRef = useRef(null);
  const decorationsRef = useRef([]);

  const handleMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;

    monaco.editor.defineTheme("flowcode-dark", {
      base: "vs-dark",
      inherit: true,
      rules: [],
      colors: {
        "editor.background": "#0A0A0A",
        "editor.foreground": "#F5F5F5",
        "editorLineNumber.foreground": "#404040",
        "editorLineNumber.activeForeground": "#FACC15",
        "editor.lineHighlightBackground": "#141414",
        "editorCursor.foreground": "#FACC15",
        "editor.selectionBackground": "#FACC1533",
        "editorIndentGuide.background": "#1A1A1A",
        "editorGutter.background": "#0A0A0A",
      },
    });
    monaco.editor.setTheme("flowcode-dark");
  };

  useEffect(() => {
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    if (!editor || !monaco) return;
    if (!activeLine) {
      decorationsRef.current = editor.deltaDecorations(decorationsRef.current, []);
      return;
    }
    decorationsRef.current = editor.deltaDecorations(decorationsRef.current, [
      {
        range: new monaco.Range(activeLine, 1, activeLine, 1),
        options: {
          isWholeLine: true,
          className: "flowcode-active-line",
          linesDecorationsClassName: "border-l-2 border-amber-400",
        },
      },
    ]);
    editor.revealLineInCenterIfOutsideViewport(activeLine);
  }, [activeLine]);

  const monacoLang = language === "cpp" ? "cpp" : language === "java" ? "java" : language === "javascript" ? "javascript" : "python";

  return (
    <Editor
      height="100%"
      language={monacoLang}
      value={value}
      onChange={(v) => onChange?.(v ?? "")}
      onMount={handleMount}
      theme="flowcode-dark"
      options={{
        fontFamily: "JetBrains Mono, monospace",
        fontSize: 13,
        lineHeight: 22,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        smoothScrolling: true,
        padding: { top: 16, bottom: 16 },
        renderLineHighlight: "none",
        scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
        automaticLayout: true,
        wordWrap: "on",
        glyphMargin: true,
      }}
    />
  );
}

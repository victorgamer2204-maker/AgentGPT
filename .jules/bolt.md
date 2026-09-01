# Bolt's Journal - Critical Learnings

## 2026-03-31 - Chat Message & Markdown Renderer Re-renders
**Learning:** In the chat interface (`ChatWindow` / `Chat`), updates to local state such as `chatInput` on every keystroke cause parent components to re-render. Without `React.memo`, every `ChatMessage` and expensive `MarkdownRenderer` (which runs regex markdown parsing and code highlighting) re-renders for every typed character and agent lifecycle update.
**Action:** Wrap `ChatMessage` and `MarkdownRenderer` with `React.memo` to skip redundant re-renders when message props haven't changed.

## 2026-09-10 - Memoization of Chat Message Components
**Learning:** In chat/stream interfaces (such as `ChatWindow` rendering `ChatMessage` items from Zustand stores), appending or updating messages triggers re-renders of the entire message list. Wrapping individual message items in `React.memo` prevents O(N) component re-renders per message update without complex virtual list refactoring.
**Action:** When working on streaming or list-heavy UI views in Next.js/React applications, ensure list item components with stable props are memoized with `React.memo`.

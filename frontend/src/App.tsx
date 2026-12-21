import { Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { About } from "./pages/About";
import { Dashboard } from "./pages/Dashboard";
import { GenerateNotes } from "./pages/GenerateNotes";
import { Library } from "./pages/Library";
import { NoteEditor } from "./pages/NoteEditor";
import { Queue } from "./pages/Queue";
import { Settings } from "./pages/Settings";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="generate" element={<GenerateNotes />} />
        <Route path="library" element={<Library />} />
        <Route path="library/:noteId" element={<NoteEditor />} />
        <Route path="queue" element={<Queue />} />
        <Route path="settings" element={<Settings />} />
        <Route path="about" element={<About />} />
      </Route>
    </Routes>
  );
}

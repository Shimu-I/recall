export function About() {
  return (
    <div className="max-w-2xl space-y-4 text-sm text-slate-700">
      <h1 className="text-2xl font-semibold text-brand-700">About Recall</h1>
      <p className="italic">
        Preserve what the speaker teaches. Improve how the information is organized. Never invent what the speaker did not say.
      </p>
      <p>
        Recall is a local-first tool that turns YouTube videos into study notes. Transcripts and notes stay on this computer.
        Only the YouTube lookup needs the internet; note generation uses a local Ollama model.
      </p>
      <h2 className="font-semibold text-slate-900">How the notes are made</h2>
      <ol className="list-decimal space-y-1 pl-5">
        <li>Captions are retrieved from YouTube (or you provide a transcript).</li>
        <li>The transcript is split into chunks and a local model extracts the topics, definitions and steps.</li>
        <li>Items are grouped by topic and written up as notes, in Strict Extraction or Organized Study Notes mode.</li>
        <li>Each note block cites the transcript segments it came from, and automatic checks flag anything unsupported.</li>
        <li>Notes can be edited and exported as Markdown, DOCX or PDF.</li>
      </ol>
      <h2 className="font-semibold text-slate-900">Limits to keep in mind</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>Small local models can misunderstand or omit content. Use “Show source” for anything important.</li>
        <li>The automatic checks are heuristics, not proof. They can miss subtle changes of meaning.</li>
        <li>Auto-generated captions can misspell technical terms.</li>
        <li>Use Recall only for content you are allowed to access. It does not bypass access restrictions.</li>
      </ul>
      <p className="text-xs text-slate-500">Documentation: README.md and docs/ in the project folder.</p>
    </div>
  );
}

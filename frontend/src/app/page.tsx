import { SuggestionsBoard } from "@/components/SuggestionsBoard";

export default function TodayPage() {
  return (
    <>
      <h1 className="px-4 pt-4 text-xl font-semibold">Vorschläge für heute</h1>
      <SuggestionsBoard />
    </>
  );
}

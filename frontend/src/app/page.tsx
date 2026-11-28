import { PageHeader } from "@/components/PageHeader";
import { SuggestionsBoard } from "@/components/SuggestionsBoard";

export default function TodayPage() {
  return (
    <>
      <PageHeader title="Today’s ideas" subtitle="Pick what to post, tweak the wording, then publish." />
      <SuggestionsBoard />
    </>
  );
}

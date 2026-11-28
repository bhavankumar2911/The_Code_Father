import { PageHeader } from "@/components/PageHeader";
import { SettingsForm } from "@/components/SettingsForm";

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" subtitle="How often, when and where we post." />
      <SettingsForm />
    </>
  );
}

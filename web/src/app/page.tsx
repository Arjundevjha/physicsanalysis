import analyticsData from "@/data/analytics.json";
import { PhysicsArchiveApp } from "@/components/PhysicsArchiveApp";
import type { AnalyticsDataset } from "@/types/analytics";

export default function HomePage() {
  return <PhysicsArchiveApp data={analyticsData as unknown as AnalyticsDataset} />;
}

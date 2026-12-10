import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoadingCards } from "@/components/patterns/states";
import { ReportView } from "./report-view";

export const metadata = { title: "Report" };

export default function ReportPage() {
  return <PageTransition><Suspense fallback={<LoadingCards count={3} />}><ReportView /></Suspense></PageTransition>;
}

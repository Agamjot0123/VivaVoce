import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoadingCards } from "@/components/patterns/states";
import { CohortView } from "./cohort-view";

export const metadata = { title: "Cohort" };

export default function CohortPage() {
  return <PageTransition><Suspense fallback={<LoadingCards />}><CohortView /></Suspense></PageTransition>;
}

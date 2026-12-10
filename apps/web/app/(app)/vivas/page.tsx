import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoadingCards } from "@/components/patterns/states";
import { VivasView } from "./vivas-view";

export const metadata = { title: "Vivas" };

export default function VivasPage() {
  return <PageTransition><Suspense fallback={<LoadingCards variant="row" />}><VivasView /></Suspense></PageTransition>;
}

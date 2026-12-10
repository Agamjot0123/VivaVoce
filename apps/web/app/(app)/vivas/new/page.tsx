import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoadingCards } from "@/components/patterns/states";
import { NewVivaView } from "./new-view";

export const metadata = { title: "New viva" };

export default function NewVivaPage() {
  return <PageTransition><Suspense fallback={<LoadingCards count={1} />}><NewVivaView /></Suspense></PageTransition>;
}

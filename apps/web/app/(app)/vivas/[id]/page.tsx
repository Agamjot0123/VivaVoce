import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoadingCards } from "@/components/patterns/states";
import { PrepView } from "./prep-view";

export const metadata = { title: "Prepare" };

export default function PrepPage() {
  return <PageTransition><Suspense fallback={<LoadingCards count={2} />}><PrepView /></Suspense></PageTransition>;
}

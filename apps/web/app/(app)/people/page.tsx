import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoadingCards } from "@/components/patterns/states";
import { PeopleView } from "./people-view";

export const metadata = { title: "People" };

export default function PeoplePage() {
  return <PageTransition><Suspense fallback={<LoadingCards />}><PeopleView /></Suspense></PageTransition>;
}

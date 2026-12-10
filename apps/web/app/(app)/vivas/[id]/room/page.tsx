import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoadingCards } from "@/components/patterns/states";
import { RoomView } from "./room-view";

export const metadata = { title: "Viva room" };

export default function RoomPage() {
  return <PageTransition><Suspense fallback={<div className="p-6"><LoadingCards count={1} /></div>}><RoomView /></Suspense></PageTransition>;
}

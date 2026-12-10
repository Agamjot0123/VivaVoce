/** Where a viva lives for its status: report once scored, the room while it runs, otherwise prep. */
export function vivaPath(idOrCode: string, status: string): string {
  if (status === "completed") return `/vivas/${idOrCode}/report`;
  if (status === "in_progress" || status === "scoring") return `/vivas/${idOrCode}/room`;
  return `/vivas/${idOrCode}`;
}

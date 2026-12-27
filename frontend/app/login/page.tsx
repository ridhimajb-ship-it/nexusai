import Login from "@/components/login";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ expired?: string }>;
}) {
  return <Login expired={(await searchParams).expired === "1"} />;
}

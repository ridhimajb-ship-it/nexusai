import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import Workspace from "@/components/workspace";
export default async function Home() {
  if (!(await cookies()).has("nexus_session")) redirect("/login");
  return <Workspace />;
}

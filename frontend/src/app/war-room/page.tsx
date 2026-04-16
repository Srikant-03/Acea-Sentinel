import { redirect } from "next/navigation"
import { auth } from "@/auth"
import WarRoomClient from "./WarRoomClient"

export const dynamic = "force-dynamic"

export default async function WarRoomPage() {
  const session = await auth()

  if (!session) {
    redirect("/")
  }

  return <WarRoomClient />
}

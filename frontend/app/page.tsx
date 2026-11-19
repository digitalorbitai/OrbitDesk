import { redirect } from "next/navigation";
import { APP_ROUTES } from "@/lib/api-constants";

// The starter page is gone: the app begins at the sign-in screen.
export default function Home() {
  redirect(APP_ROUTES.login);
}

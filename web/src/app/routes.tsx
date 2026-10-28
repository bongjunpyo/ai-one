import { createBrowserRouter, type RouteObject } from "react-router";
import { AppShell } from "./AppShell";
import { RedirectIfAuthed, RequireAuth } from "./guards";
import { NotFoundPage } from "@/pages/placeholders";
import { CalendarPage } from "@/pages/CalendarPage";
import { CertsPage } from "@/pages/CertsPage";
import { IntroPage } from "@/pages/IntroPage";
import { MyPage } from "@/pages/MyPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { RoadmapPage } from "@/pages/RoadmapPage";
import { SignupPage } from "@/pages/SignupPage";
import { VerifyPage } from "@/pages/VerifyPage";

// 계획서 §3 라우트. 화면 상태(학과·직무·학기·월)는 URL 쿼리가 정본이다.
export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    children: [
      {
        element: <RedirectIfAuthed />,
        children: [
          { path: "/", element: <IntroPage /> },
          { path: "/signup", element: <SignupPage /> },
          { path: "/reset-password", element: <ResetPasswordPage /> },
        ],
      },
      {
        element: <RequireAuth />,
        children: [
          { path: "/verify", element: <VerifyPage /> },
          { path: "/roadmap", element: <RoadmapPage /> },
          { path: "/certs", element: <CertsPage /> },
          { path: "/calendar", element: <CalendarPage /> },
          { path: "/me", element: <MyPage /> },
        ],
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];

export const createAppRouter = () => createBrowserRouter(routes);

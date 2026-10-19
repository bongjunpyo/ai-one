import { createBrowserRouter } from "react-router";
import { Placeholder } from "@/app/Placeholder";

// FE-02에서 / · /signup · /reset-password · /roadmap · /certs · /calendar · /me 로 늘어난다 (계획 §3 라우트).
export const router = createBrowserRouter([{ path: "/", element: <Placeholder /> }]);

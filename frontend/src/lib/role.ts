import type { UserRole } from "../types/auth";

export function dashboardPathByRole(role: UserRole): string {
  if (role === "student") {
    return "/dashboard/student";
  }

  if (role === "teacher") {
    return "/dashboard/teacher";
  }

  return "/dashboard/admin";
}

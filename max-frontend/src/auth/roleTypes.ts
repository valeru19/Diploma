export type UserRole = "dean_operator" | "student";

export function isStudentRole(role: string | undefined): boolean {
  return role === "student";
}

export function homePathForRole(role: string | undefined): string {
  return isStudentRole(role) ? "/student" : "/messages";
}

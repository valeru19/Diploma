/**
 * Вход обучающегося: initData + номер зачётной книжки + ФИО.
 */
import { clearBearerAccessToken, setBearerAccessToken } from "@/api/authBearer";
import { apiClient } from "@/api/client";

export interface StudentLoginResponse {
  authenticated: boolean;
  access_token?: string | null;
  full_name: string;
  study_group: string;
  student_roster_pk: number;
}

export async function authStudent(
  initData: string,
  externalStudentId: string,
  fullName: string,
): Promise<StudentLoginResponse> {
  const { data } = await apiClient.post<StudentLoginResponse>("/auth/max/student", {
    init_data: initData,
    external_student_id: externalStudentId,
    full_name: fullName,
  });
  if (data.access_token) {
    setBearerAccessToken(data.access_token);
  }
  return data;
}

export function clearStudentSession(): void {
  clearBearerAccessToken();
}

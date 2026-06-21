import { apiClient } from "@/api/client";

export interface StudentInfoBlock {
  block_key: string;
  title: string;
  content_html: string;
  sort_order: number;
}

export interface StudentProfile {
  full_name: string;
  study_group: string;
  student_roster_pk: number;
  gender: string;
  study_form: string;
}

export async function fetchStudentProfile(): Promise<StudentProfile> {
  const { data } = await apiClient.get<StudentProfile>("/student/me");
  return data;
}

export async function fetchStudentInfoBlocks(): Promise<StudentInfoBlock[]> {
  const { data } = await apiClient.get<StudentInfoBlock[]>("/student/info-blocks");
  return data;
}

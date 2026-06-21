import { apiClient } from "@/api/client";

export interface CertificateTypeVariant {
  variant_code: string;
  title: string;
  description?: string | null;
}

export interface CertificateType {
  primary_key: number;
  code: string;
  short_title: string;
  full_title: string;
  description?: string | null;
  requires_variant: boolean;
  required_study_form?: string | null;
  variants: CertificateTypeVariant[];
}

export interface CertificateRequest {
  primary_key: number;
  certificate_type_id: number;
  certificate_type_code: string;
  certificate_type_title: string;
  variant_code?: string | null;
  variant_title?: string | null;
  language: string;
  copies_count: number;
  status: string;
  created_at: string;
  updated_at: string;
  student_full_name?: string | null;
  student_study_group?: string | null;
}

export interface CertificateRequestList {
  items: CertificateRequest[];
  total: number;
}

export async function fetchCertificateTypes(): Promise<CertificateType[]> {
  const { data } = await apiClient.get<CertificateType[]>("/student/certificate-types");
  return data;
}

export async function fetchMyCertificateRequests(params?: {
  status?: string;
}): Promise<CertificateRequest[]> {
  const { data } = await apiClient.get<CertificateRequest[]>("/student/certificate-requests", {
    params,
  });
  return data;
}

export async function createCertificateRequest(payload: {
  certificate_type_id: number;
  variant_code?: string | null;
  copies_count: number;
}): Promise<CertificateRequest> {
  const { data } = await apiClient.post<CertificateRequest>("/student/certificate-requests", payload);
  return data;
}

export async function fetchDeanCertificateRequests(params?: {
  status?: string;
  skip?: number;
  limit?: number;
}): Promise<CertificateRequestList> {
  const { data } = await apiClient.get<CertificateRequestList>("/certificate-requests", { params });
  return data;
}

export async function updateCertificateRequestStatus(
  requestPrimaryKey: number,
  status: string,
): Promise<CertificateRequest> {
  const { data } = await apiClient.patch<CertificateRequest>(
    `/certificate-requests/${requestPrimaryKey}`,
    { status },
  );
  return data;
}

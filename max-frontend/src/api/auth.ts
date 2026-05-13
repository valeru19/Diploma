import { apiClient } from "@/api/client";

export interface AuthToken {
  access_token: string;
  token_type: string;
}

export interface MaxInitAuthResponse {
  password_required: boolean;
  token: AuthToken | null;
}

export async function authInit(initData: string): Promise<MaxInitAuthResponse> {
  const { data } = await apiClient.post<MaxInitAuthResponse>("/auth/max/init", {
    init_data: initData,
  });
  return data;
}

export async function authWithPassword(initData: string, password: string): Promise<AuthToken> {
  const { data } = await apiClient.post<AuthToken>("/auth/max/password", {
    init_data: initData,
    password,
  });
  return data;
}

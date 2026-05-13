import { apiClient } from "@/api/client";

export interface BroadcastResultDTO {
  sent: number;
  failed: number;
}

export async function triggerStartupBroadcast(): Promise<BroadcastResultDTO> {
  const { data } = await apiClient.post<BroadcastResultDTO>("/broadcast/startup");
  return data;
}

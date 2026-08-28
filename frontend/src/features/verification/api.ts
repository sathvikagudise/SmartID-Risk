import { apiClient } from "@/lib/api-client";
import type { HistoryResponse, VerificationReport } from "./types";

export async function uploadFiles(idImage: File, selfie: File): Promise<{ request_id: string }> {
  const fd = new FormData();
  fd.append("id_image", idImage);
  fd.append("selfie", selfie);
  const res = await apiClient.post("/verify/upload", fd, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function runVerification(requestId: string): Promise<{ report: VerificationReport }> {
  const fd = new FormData();
  fd.append("request_id", requestId);
  const res = await apiClient.post("/verify/run", fd, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function uploadAndRun(idImage: File, selfie: File): Promise<VerificationReport> {
  const { request_id } = await uploadFiles(idImage, selfie);
  const { report } = await runVerification(request_id);
  return report;
}

export async function getHistory(page = 1, perPage = 20): Promise<HistoryResponse> {
  const res = await apiClient.get(`/verify/history?page=${page}&per_page=${perPage}`);
  return res.data;
}

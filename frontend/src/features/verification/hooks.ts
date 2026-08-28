import { useMutation, useQuery } from "@tanstack/react-query";
import * as verificationApi from "./api";
export function useVerification() {
  return useMutation({
    mutationFn: ({ idImage, selfie }: { idImage: File; selfie: File }) =>
      verificationApi.uploadAndRun(idImage, selfie),
  });
}

export function useHistory(page = 1) {
  return useQuery({
    queryKey: ["verification-history", page],
    queryFn: () => verificationApi.getHistory(page),
  });
}

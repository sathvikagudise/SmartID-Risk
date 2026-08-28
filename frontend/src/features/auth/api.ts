import * as authStorage from "@/lib/auth-storage";
import { apiClient } from "@/lib/api-client";
import type { AuthResponse, LoginRequest, RegisterRequest, User } from "./types";

export async function login(data: LoginRequest): Promise<AuthResponse> {
  const res = await apiClient.post("/auth/login", data);
  return res.data;
}

export async function register(data: RegisterRequest): Promise<User> {
  const res = await apiClient.post("/auth/register", data);
  return res.data;
}

export async function getMe(): Promise<User> {
  const res = await apiClient.get("/auth/me");
  return res.data;
}

export async function getUsers(): Promise<User[]> {
  const res = await apiClient.get("/auth/users");
  return res.data;
}

export function logout(): void {
  authStorage.clearToken();
}

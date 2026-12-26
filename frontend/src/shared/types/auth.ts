export interface AuthStatus {
  auth_required: boolean;
  authenticated: boolean;
}

export interface LoginPayload {
  username: string;
  password: string;
}

const DEV_USER_STORAGE_KEY = "trademind.devUserId";

export function getStoredDevUserId(): string {
  return window.localStorage.getItem(DEV_USER_STORAGE_KEY) ?? "";
}

export function storeDevUserId(userId: string): void {
  const trimmed = userId.trim();
  if (trimmed) {
    window.localStorage.setItem(DEV_USER_STORAGE_KEY, trimmed);
  } else {
    window.localStorage.removeItem(DEV_USER_STORAGE_KEY);
  }
}

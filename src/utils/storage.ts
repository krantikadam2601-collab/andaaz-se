const SAVED_RECIPES_KEY = 'andaaz_se_saved_recipes_v1';

export function readSavedRecipeIds(): string[] {
  try {
    const raw = window.localStorage.getItem(SAVED_RECIPES_KEY);
    if (!raw) return ['masala-chai', 'suji-halwa'];
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      return parsed.filter((item): item is string => typeof item === 'string');
    }
    return ['masala-chai', 'suji-halwa'];
  } catch {
    return ['masala-chai', 'suji-halwa'];
  }
}

export function writeSavedRecipeIds(ids: string[]): void {
  try {
    window.localStorage.setItem(SAVED_RECIPES_KEY, JSON.stringify(ids));
  } catch {
    // Ignore storage quota or private-mode errors gracefully
  }
}

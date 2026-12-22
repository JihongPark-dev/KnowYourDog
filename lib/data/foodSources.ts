/**
 * Trusted sites for food safety and recipe content (D-015). Separate from the breed-facts list
 * (ml/breed_facts/trusted_sources.json). Adding a site is a reviewed change: say why in the commit.
 * Not sources on their own: recipe blogs, pet-food brand sites, social media, Wikipedia, AI-drafted text.
 * Pure (no React Native imports) so tests can use it.
 */

export const TRUSTED_FOOD_DOMAINS: Record<string, string> = {
  'aspca.org': 'ASPCA Animal Poison Control',
  'petpoisonhelpline.com': 'Pet Poison Helpline',
  'merckvetmanual.com': 'Merck Veterinary Manual',
  'fda.gov': 'U.S. Food and Drug Administration',
  'wsava.org': 'World Small Animal Veterinary Association (nutrition guidelines)',
  'acvn.org': 'American College of Veterinary Nutrition',
  'tufts.edu': 'Tufts Cummings School of Veterinary Medicine (incl. Petfoodology)',
  'cornell.edu': 'Cornell University College of Veterinary Medicine',
  'ucdavis.edu': 'UC Davis School of Veterinary Medicine',
  'akc.org': 'American Kennel Club',
  'ncbi.nlm.nih.gov': 'PubMed / PMC (peer-reviewed literature)',
  'doi.org': 'DOI link to a peer-reviewed paper',
  'fdc.nal.usda.gov': 'USDA FoodData Central (ingredient calories)',
};

export interface FoodSource {
  /** Short name shown in the app, e.g. "ASPCA". */
  site: string;
  title: string;
  url: string;
}

/** https and a trusted domain or one of its subdomains. */
export function isTrustedFoodUrl(url: string): boolean {
  const m = /^https:\/\/([^/?#]+)/i.exec(url);
  if (!m) return false;
  const host = m[1].toLowerCase();
  return Object.keys(TRUSTED_FOOD_DOMAINS).some((d) => host === d || host.endsWith(`.${d}`));
}

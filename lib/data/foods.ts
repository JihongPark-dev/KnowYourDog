/**
 * Human foods and whether dogs can eat them.
 *
 * Sources to cross-check when editing: ASPCA Animal Poison Control
 * ("People Foods to Avoid Feeding Your Pets"), AKC, and veterinary references.
 * Keep `note` short and practical. This is general guidance, not veterinary advice.
 */

export type FoodStatus = 'safe' | 'caution' | 'toxic';

export interface FoodItem {
  name: string;
  status: FoodStatus;
  note: string;
}

// prettier-ignore
export const FOODS: FoodItem[] = [
  // Toxic
  { name: 'Chocolate', status: 'toxic', note: 'Contains theobromine and caffeine. Dark and baking chocolate are the most dangerous.' },
  { name: 'Grapes & raisins', status: 'toxic', note: 'Can cause sudden kidney failure, even in small amounts.' },
  { name: 'Xylitol (sugar-free gum, some peanut butters)', status: 'toxic', note: 'Causes a rapid drop in blood sugar and liver damage. Check labels.' },
  { name: 'Onions', status: 'toxic', note: 'Damages red blood cells, whether raw, cooked or powdered.' },
  { name: 'Garlic', status: 'toxic', note: 'Same family as onions and even more potent.' },
  { name: 'Leeks & chives', status: 'toxic', note: 'Allium family, same risk as onions.' },
  { name: 'Macadamia nuts', status: 'toxic', note: 'Causes weakness, vomiting, tremors and fever.' },
  { name: 'Alcohol', status: 'toxic', note: 'Even small amounts can cause dangerous poisoning.' },
  { name: 'Coffee, tea & energy drinks', status: 'toxic', note: 'Caffeine can cause restlessness, a racing heart and seizures.' },
  { name: 'Raw yeast dough', status: 'toxic', note: 'Expands in the stomach and produces alcohol.' },
  { name: 'Avocado (pit, skin, leaves)', status: 'toxic', note: 'Contains persin, and the pit is a choking or blockage risk.' },
  { name: 'Cooked bones', status: 'toxic', note: 'Splinter easily and can tear the gut or cause blockages.' },
  { name: 'Fruit pits & seeds (cherry, peach, plum, apple)', status: 'toxic', note: 'Contain cyanide compounds and are a choking hazard.' },
  { name: 'Nutmeg', status: 'toxic', note: 'Large amounts can cause tremors and seizures.' },

  // Caution
  { name: 'Cheese', status: 'caution', note: 'Okay in small amounts; many dogs are lactose intolerant and it is high in fat.' },
  { name: 'Milk', status: 'caution', note: 'Can cause diarrhea in lactose-intolerant dogs.' },
  { name: 'Peanut butter', status: 'caution', note: 'Fine if unsalted and free of xylitol; it is high in calories.' },
  { name: 'Ham & bacon', status: 'caution', note: 'Very salty and fatty, which can trigger pancreatitis.' },
  { name: 'Corn', status: 'caution', note: 'Kernels are fine; never give the cob, which can cause blockages.' },
  { name: 'Tomatoes', status: 'caution', note: 'Ripe fruit is okay; green parts and stems are not.' },
  { name: 'Cashews', status: 'caution', note: 'Only a few, unsalted and roasted; high in fat.' },
  { name: 'Almonds', status: 'caution', note: 'Hard to digest and a choking risk; better avoided.' },
  { name: 'Raw eggs', status: 'caution', note: 'Risk of salmonella; cooked eggs are better.' },
  { name: 'Raw meat & fish', status: 'caution', note: 'Bacteria and parasite risk; ask your vet before feeding raw.' },
  { name: 'Salt & salty snacks', status: 'caution', note: 'Too much causes excessive thirst and can lead to sodium poisoning.' },

  // Safe (in moderation, plain, no seasoning)
  { name: 'Carrots', status: 'safe', note: 'Low-calorie, crunchy snack that is good for teeth.' },
  { name: 'Blueberries', status: 'safe', note: 'Antioxidant-rich, bite-sized treat.' },
  { name: 'Apples (no core or seeds)', status: 'safe', note: 'Remove the core and seeds first.' },
  { name: 'Bananas', status: 'safe', note: 'Fine as an occasional treat; high in sugar.' },
  { name: 'Watermelon (seedless, no rind)', status: 'safe', note: 'Hydrating; remove the seeds and rind.' },
  { name: 'Strawberries', status: 'safe', note: 'Fine in moderation; cut them up for small dogs.' },
  { name: 'Pumpkin (plain, cooked)', status: 'safe', note: 'Good for digestion. Not pumpkin pie filling.' },
  { name: 'Sweet potato (cooked)', status: 'safe', note: 'Cook it plain with no butter or spices.' },
  { name: 'Green beans', status: 'safe', note: 'Plain and unsalted; a good low-calorie filler.' },
  { name: 'Cucumber', status: 'safe', note: 'Very low-calorie and hydrating.' },
  { name: 'Plain cooked chicken', status: 'safe', note: 'Boneless and unseasoned; a classic bland-diet food.' },
  { name: 'Plain cooked turkey', status: 'safe', note: 'Remove the skin, fat and bones.' },
  { name: 'Cooked salmon', status: 'safe', note: 'Fully cooked and boneless; never raw.' },
  { name: 'Cooked eggs', status: 'safe', note: 'A good source of protein; no seasoning.' },
  { name: 'White rice (cooked)', status: 'safe', note: 'Easy on upset stomachs.' },
  { name: 'Plain oatmeal (cooked)', status: 'safe', note: 'Cook it with water and no sugar.' },
  { name: 'Plain yogurt', status: 'safe', note: 'Only unsweetened and free of xylitol.' },
];

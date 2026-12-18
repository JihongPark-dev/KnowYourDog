/**
 * Breed profiles for the 118 dog classes in ImageNet-1k.
 *
 * ORDER MATTERS: entry i corresponds to model output index DOG_CLASS_START + i
 * in the MobileNet v1 quant labels file (assets/models/labels_mobilenet_quant_v1_224.txt,
 * which has "background" at index 0, so dogs are indices 152..269).
 *
 * When the model is replaced (see docs/BREED_MODEL.md), regenerate this mapping.
 */

export type Size = 'toy' | 'small' | 'medium' | 'large' | 'giant';
export type Energy = 'low' | 'moderate' | 'high';

export interface BreedProfile {
  id: string;
  name: string;
  group: string;
  size: Size;
  energy: Energy;
  blurb: string;
}

/** First dog class index in the model output (labels file with background at 0). */
export const DOG_CLASS_START = 152;

type Row = [id: string, name: string, group: string, size: Size, energy: Energy, blurb: string];

// prettier-ignore
const ROWS: Row[] = [
  ['chihuahua', 'Chihuahua', 'Toy', 'toy', 'moderate', 'Tiny but bold; often bonds strongly with one person.'],
  ['japanese_chin', 'Japanese Chin', 'Toy', 'toy', 'low', 'Cat-like, quiet companion with a distinctive flat face.'],
  ['maltese', 'Maltese', 'Toy', 'toy', 'moderate', 'Silky white coat and a gentle, playful lapdog temperament.'],
  ['pekingese', 'Pekingese', 'Toy', 'toy', 'low', 'Dignified and independent, with a long flowing coat.'],
  ['shih_tzu', 'Shih Tzu', 'Toy', 'small', 'low', 'Affectionate companion bred to be a house dog.'],
  ['cavalier', 'Cavalier King Charles Spaniel', 'Toy', 'small', 'moderate', 'Sweet, adaptable and eager to please.'],
  ['papillon', 'Papillon', 'Toy', 'toy', 'high', 'Named for its butterfly-shaped ears; quick learner.'],
  ['toy_terrier', 'Toy Terrier', 'Toy', 'toy', 'high', 'Small, alert and spirited terrier type.'],
  ['rhodesian_ridgeback', 'Rhodesian Ridgeback', 'Hound', 'large', 'high', 'Recognizable by the ridge of hair running against the grain on its back.'],
  ['afghan_hound', 'Afghan Hound', 'Hound', 'large', 'high', 'Elegant sighthound with a long silky coat.'],
  ['basset_hound', 'Basset Hound', 'Hound', 'medium', 'low', 'Short legs, long ears and one of the best noses around.'],
  ['beagle', 'Beagle', 'Hound', 'small', 'high', 'Friendly scent hound that loves to follow its nose.'],
  ['bloodhound', 'Bloodhound', 'Hound', 'large', 'moderate', 'Famous tracker with loose skin and droopy ears.'],
  ['bluetick_coonhound', 'Bluetick Coonhound', 'Hound', 'large', 'high', 'Mottled blue coat and a loud, musical bay.'],
  ['black_and_tan_coonhound', 'Black and Tan Coonhound', 'Hound', 'large', 'moderate', 'Easygoing at home, tireless on a trail.'],
  ['treeing_walker_coonhound', 'Treeing Walker Coonhound', 'Hound', 'large', 'high', 'Fast, athletic American hunting hound.'],
  ['english_foxhound', 'English Foxhound', 'Hound', 'large', 'high', 'Pack hound bred for stamina.'],
  ['redbone_coonhound', 'Redbone Coonhound', 'Hound', 'large', 'high', 'Solid red coat and an even temper.'],
  ['borzoi', 'Borzoi', 'Hound', 'giant', 'moderate', 'Graceful Russian sighthound, calm indoors.'],
  ['irish_wolfhound', 'Irish Wolfhound', 'Hound', 'giant', 'moderate', 'One of the tallest breeds; gentle giant.'],
  ['italian_greyhound', 'Italian Greyhound', 'Toy', 'small', 'moderate', 'A miniature sighthound that loves warmth and comfort.'],
  ['whippet', 'Whippet', 'Hound', 'medium', 'moderate', 'Sprinter outdoors, couch lover indoors.'],
  ['ibizan_hound', 'Ibizan Hound', 'Hound', 'large', 'high', 'Agile sighthound with large upright ears.'],
  ['norwegian_elkhound', 'Norwegian Elkhound', 'Hound', 'medium', 'high', 'Hardy spitz-type hunter with a thick gray coat.'],
  ['otterhound', 'Otterhound', 'Hound', 'large', 'moderate', 'Shaggy, water-loving scent hound.'],
  ['saluki', 'Saluki', 'Hound', 'large', 'high', 'Ancient sighthound built for speed and endurance.'],
  ['scottish_deerhound', 'Scottish Deerhound', 'Hound', 'giant', 'moderate', 'Rough-coated giant sighthound with a gentle nature.'],
  ['weimaraner', 'Weimaraner', 'Sporting', 'large', 'high', 'Silver-gray hunting dog that needs lots of exercise.'],
  ['staffordshire_bull_terrier', 'Staffordshire Bull Terrier', 'Terrier', 'medium', 'high', 'Muscular, affectionate and people-loving.'],
  ['american_staffordshire_terrier', 'American Staffordshire Terrier', 'Terrier', 'medium', 'high', 'Strong, confident and loyal; one of the pit bull–type breeds.'],
  ['bedlington_terrier', 'Bedlington Terrier', 'Terrier', 'medium', 'moderate', 'Lamb-like look with a surprisingly fast turn of speed.'],
  ['border_terrier', 'Border Terrier', 'Terrier', 'small', 'high', 'Otter-shaped head and a good-natured, plucky attitude.'],
  ['kerry_blue_terrier', 'Kerry Blue Terrier', 'Terrier', 'medium', 'high', 'Soft, wavy blue-gray coat.'],
  ['irish_terrier', 'Irish Terrier', 'Terrier', 'medium', 'high', 'Fiery red coat and a bold personality.'],
  ['norfolk_terrier', 'Norfolk Terrier', 'Terrier', 'small', 'moderate', 'Small, sturdy terrier with folded ears.'],
  ['norwich_terrier', 'Norwich Terrier', 'Terrier', 'small', 'moderate', 'Like the Norfolk, but with prick ears.'],
  ['yorkshire_terrier', 'Yorkshire Terrier', 'Toy', 'toy', 'moderate', 'Big personality in a small, silky package.'],
  ['wire_fox_terrier', 'Wire Fox Terrier', 'Terrier', 'small', 'high', 'Energetic, clever and always alert.'],
  ['lakeland_terrier', 'Lakeland Terrier', 'Terrier', 'small', 'high', 'Confident little working terrier.'],
  ['sealyham_terrier', 'Sealyham Terrier', 'Terrier', 'small', 'moderate', 'Low-slung, white-coated and good-humored.'],
  ['airedale_terrier', 'Airedale Terrier', 'Terrier', 'medium', 'high', 'The largest terrier, often called the "King of Terriers".'],
  ['cairn_terrier', 'Cairn Terrier', 'Terrier', 'small', 'high', 'Scrappy, shaggy and curious.'],
  ['australian_terrier', 'Australian Terrier', 'Terrier', 'small', 'high', 'Small, tough and spirited.'],
  ['dandie_dinmont_terrier', 'Dandie Dinmont Terrier', 'Terrier', 'small', 'moderate', 'Long body and a distinctive topknot of hair.'],
  ['boston_terrier', 'Boston Terrier', 'Non-Sporting', 'small', 'moderate', 'Tuxedo-marked, friendly "American Gentleman".'],
  ['miniature_schnauzer', 'Miniature Schnauzer', 'Terrier', 'small', 'moderate', 'Bearded, alert and family-friendly.'],
  ['giant_schnauzer', 'Giant Schnauzer', 'Working', 'large', 'high', 'Powerful, intelligent working dog.'],
  ['standard_schnauzer', 'Standard Schnauzer', 'Working', 'medium', 'high', 'Versatile and smart, the original schnauzer.'],
  ['scottish_terrier', 'Scottish Terrier', 'Terrier', 'small', 'moderate', 'Independent, dignified "Scottie".'],
  ['tibetan_terrier', 'Tibetan Terrier', 'Non-Sporting', 'medium', 'moderate', 'Not actually a terrier; a shaggy companion from Tibet.'],
  ['silky_terrier', 'Silky Terrier', 'Toy', 'toy', 'moderate', 'Lively toy terrier with a glossy coat.'],
  ['wheaten_terrier', 'Soft Coated Wheaten Terrier', 'Terrier', 'medium', 'high', 'Soft, wheat-colored coat and a joyful greeting style.'],
  ['westie', 'West Highland White Terrier', 'Terrier', 'small', 'moderate', 'The cheerful white "Westie".'],
  ['lhasa_apso', 'Lhasa Apso', 'Non-Sporting', 'small', 'low', 'Long-coated watchdog breed from Tibet.'],
  ['flat_coated_retriever', 'Flat-Coated Retriever', 'Sporting', 'large', 'high', 'Optimistic, glossy-coated retriever.'],
  ['curly_coated_retriever', 'Curly-Coated Retriever', 'Sporting', 'large', 'high', 'Tight curls that shed water.'],
  ['golden_retriever', 'Golden Retriever', 'Sporting', 'large', 'high', 'Friendly, eager to please and famously family-friendly.'],
  ['labrador_retriever', 'Labrador Retriever', 'Sporting', 'large', 'high', 'Outgoing, food-motivated and one of the most popular breeds in the US.'],
  ['chesapeake_bay_retriever', 'Chesapeake Bay Retriever', 'Sporting', 'large', 'high', 'Rugged water dog with an oily, wavy coat.'],
  ['german_shorthaired_pointer', 'German Shorthaired Pointer', 'Sporting', 'large', 'high', 'All-purpose hunting dog with boundless energy.'],
  ['vizsla', 'Vizsla', 'Sporting', 'medium', 'high', 'Golden-rust "velcro dog" that loves to stay close.'],
  ['english_setter', 'English Setter', 'Sporting', 'large', 'high', 'Speckled coat and a gentle, mellow nature.'],
  ['irish_setter', 'Irish Setter', 'Sporting', 'large', 'high', 'Rich red coat and a playful, outgoing spirit.'],
  ['gordon_setter', 'Gordon Setter', 'Sporting', 'large', 'high', 'Black-and-tan setter, the heaviest of the setters.'],
  ['brittany', 'Brittany', 'Sporting', 'medium', 'high', 'Compact, athletic bird dog.'],
  ['clumber_spaniel', 'Clumber Spaniel', 'Sporting', 'large', 'low', 'Heavy, laid-back spaniel.'],
  ['english_springer_spaniel', 'English Springer Spaniel', 'Sporting', 'medium', 'high', 'Friendly, eager and athletic.'],
  ['welsh_springer_spaniel', 'Welsh Springer Spaniel', 'Sporting', 'medium', 'high', 'Red-and-white spaniel, loyal to its family.'],
  ['cocker_spaniel', 'Cocker Spaniel', 'Sporting', 'medium', 'moderate', 'Gentle, merry and soft-eyed.'],
  ['sussex_spaniel', 'Sussex Spaniel', 'Sporting', 'medium', 'low', 'Long, low, golden-liver spaniel.'],
  ['irish_water_spaniel', 'Irish Water Spaniel', 'Sporting', 'large', 'high', 'Curly coat and a "rat tail"; a clown at heart.'],
  ['kuvasz', 'Kuvasz', 'Working', 'large', 'moderate', 'White Hungarian guardian, protective and independent.'],
  ['schipperke', 'Schipperke', 'Non-Sporting', 'small', 'high', 'Black, fox-faced "little captain" of Belgian barges.'],
  ['groenendael', 'Belgian Sheepdog (Groenendael)', 'Herding', 'large', 'high', 'Long black coat and an intense work ethic.'],
  ['malinois', 'Belgian Malinois', 'Herding', 'large', 'high', 'Driven working dog often used by police and military.'],
  ['briard', 'Briard', 'Herding', 'large', 'high', 'Shaggy French herder with a big heart.'],
  ['kelpie', 'Australian Kelpie', 'Herding', 'medium', 'high', 'Tireless sheep herder that needs a job.'],
  ['komondor', 'Komondor', 'Working', 'large', 'moderate', 'Famous for its corded, mop-like white coat.'],
  ['old_english_sheepdog', 'Old English Sheepdog', 'Herding', 'large', 'moderate', 'Shaggy, bear-like and good-natured.'],
  ['shetland_sheepdog', 'Shetland Sheepdog', 'Herding', 'small', 'high', 'Looks like a small Collie; bright and sensitive.'],
  ['collie', 'Collie', 'Herding', 'large', 'moderate', 'Loyal and gentle; think "Lassie".'],
  ['border_collie', 'Border Collie', 'Herding', 'medium', 'high', 'Often considered the most trainable breed; needs mental work.'],
  ['bouvier_des_flandres', 'Bouvier des Flandres', 'Herding', 'large', 'moderate', 'Rugged, bearded Belgian farm dog.'],
  ['rottweiler', 'Rottweiler', 'Working', 'large', 'moderate', 'Confident guardian, devoted to family.'],
  ['german_shepherd', 'German Shepherd', 'Herding', 'large', 'high', 'Versatile, intelligent and loyal working dog.'],
  ['doberman', 'Doberman Pinscher', 'Working', 'large', 'high', 'Sleek, alert and very trainable.'],
  ['miniature_pinscher', 'Miniature Pinscher', 'Toy', 'toy', 'high', 'Fearless "King of Toys" with a high-stepping gait.'],
  ['greater_swiss_mountain_dog', 'Greater Swiss Mountain Dog', 'Working', 'giant', 'moderate', 'Tricolor draft dog, calm and sturdy.'],
  ['bernese_mountain_dog', 'Bernese Mountain Dog', 'Working', 'giant', 'moderate', 'Gentle tricolor giant that loves cold weather.'],
  ['appenzeller', 'Appenzeller Sennenhund', 'Working', 'medium', 'high', 'Lively Swiss herding dog with a curled tail.'],
  ['entlebucher', 'Entlebucher Mountain Dog', 'Herding', 'medium', 'high', 'Smallest of the Swiss mountain dogs, very energetic.'],
  ['boxer', 'Boxer', 'Working', 'large', 'high', 'Playful, bouncy and patient with kids.'],
  ['bullmastiff', 'Bullmastiff', 'Working', 'giant', 'low', 'Quiet, powerful guardian.'],
  ['tibetan_mastiff', 'Tibetan Mastiff', 'Working', 'giant', 'moderate', 'Massive, independent guardian with a lion-like mane.'],
  ['french_bulldog', 'French Bulldog', 'Non-Sporting', 'small', 'low', 'Bat ears and a playful, easygoing nature.'],
  ['great_dane', 'Great Dane', 'Working', 'giant', 'moderate', 'Giant size, gentle temperament.'],
  ['saint_bernard', 'Saint Bernard', 'Working', 'giant', 'low', 'Famous alpine rescue dog; patient and gentle.'],
  ['eskimo_dog', 'Eskimo Dog', 'Working', 'large', 'high', 'Arctic sled dog built for cold and hard work.'],
  ['alaskan_malamute', 'Alaskan Malamute', 'Working', 'large', 'high', 'Powerful freight sled dog with a plush coat.'],
  ['siberian_husky', 'Siberian Husky', 'Working', 'medium', 'high', 'Endurance sled dog, often with striking blue eyes.'],
  ['dalmatian', 'Dalmatian', 'Non-Sporting', 'large', 'high', 'Spotted coat and lots of stamina.'],
  ['affenpinscher', 'Affenpinscher', 'Toy', 'toy', 'moderate', 'Monkey-faced, comical little terrier type.'],
  ['basenji', 'Basenji', 'Hound', 'medium', 'high', 'The "barkless" dog that yodels instead.'],
  ['pug', 'Pug', 'Toy', 'small', 'low', 'Charming, wrinkly-faced companion.'],
  ['leonberger', 'Leonberger', 'Working', 'giant', 'moderate', 'Lion-like giant with a gentle soul.'],
  ['newfoundland', 'Newfoundland', 'Working', 'giant', 'moderate', 'Massive, sweet-natured water rescue dog.'],
  ['great_pyrenees', 'Great Pyrenees', 'Working', 'giant', 'low', 'Calm, patient livestock guardian.'],
  ['samoyed', 'Samoyed', 'Working', 'medium', 'high', 'Fluffy white coat and the famous "Sammy smile".'],
  ['pomeranian', 'Pomeranian', 'Toy', 'toy', 'moderate', 'Fluffy, bold and lively.'],
  ['chow_chow', 'Chow Chow', 'Non-Sporting', 'medium', 'low', 'Lion-like mane and a blue-black tongue.'],
  ['keeshond', 'Keeshond', 'Non-Sporting', 'medium', 'moderate', 'Plush coat and "spectacle" markings around the eyes.'],
  ['brussels_griffon', 'Brussels Griffon', 'Toy', 'toy', 'moderate', 'Expressive, almost human-like face.'],
  ['pembroke_welsh_corgi', 'Pembroke Welsh Corgi', 'Herding', 'small', 'high', 'Short legs, big herding instincts.'],
  ['cardigan_welsh_corgi', 'Cardigan Welsh Corgi', 'Herding', 'small', 'high', 'The corgi with the long tail.'],
  ['toy_poodle', 'Toy Poodle', 'Toy', 'toy', 'moderate', 'Smart, low-shedding and eager to learn.'],
  ['miniature_poodle', 'Miniature Poodle', 'Non-Sporting', 'small', 'moderate', 'Intelligent, athletic and low-shedding.'],
  ['standard_poodle', 'Standard Poodle', 'Non-Sporting', 'large', 'high', 'Originally a water retriever; highly intelligent.'],
  ['xoloitzcuintli', 'Xoloitzcuintli (Mexican Hairless)', 'Non-Sporting', 'medium', 'moderate', 'Ancient, often hairless breed from Mexico.'],
];

export const BREEDS: BreedProfile[] = ROWS.map(([id, name, group, size, energy, blurb]) => ({
  id,
  name,
  group,
  size,
  energy,
  blurb,
}));

export const DOG_CLASS_COUNT = BREEDS.length; // 118

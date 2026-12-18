export interface WeddingPhotoAsset {
  url: string;
  alt: string;
  caption: string;
  sourceLabel: string;
  objectPosition?: string;
}

/**
 * Verified Wikimedia Commons photography depicting Indian wedding rituals,
 * mandap architecture, marigold garlands, and formal reception table settings.
 */
export const WEDDING_IMAGERY = {
  ceremonyHero: {
    url: "https://thumb.wikimedia.org/wikipedia/commons/thumb/1/13/Indian_Telugu_Hindu_wedding.jpg/1280px-Indian_Telugu_Hindu_wedding.jpg",
    alt: "Indian bride and groom in traditional silk attire adorned with jasmine and rose garlands beneath a crimson and gold backdrop",
    caption: "Ceremony Blessings & Silk Garlands",
    sourceLabel: "Wikimedia Commons (Indian Telugu Hindu wedding)",
    objectPosition: "50% 28%",
  },
  mandapCanopy: {
    url: "https://thumb.wikimedia.org/wikipedia/commons/thumb/d/dd/A_fancy_Indian_wedding_taking_place_in_Puducherry%2C_Tamil_Nadu%2C_India.jpg/1280px-A_fancy_Indian_wedding_taking_place_in_Puducherry%2C_Tamil_Nadu%2C_India.jpg",
    alt: "Ornate carved Indian wedding mandap draped with cascading jasmine garlands and fresh floral crowns",
    caption: "Carved Mandap & Jasmine Drapes",
    sourceLabel: "Wikimedia Commons (Puducherry Indian wedding)",
    objectPosition: "50% 24%",
  },
  marigoldGarland: {
    url: "https://thumb.wikimedia.org/wikipedia/commons/thumb/7/71/Marigold_Flowers_as_garland_in_India.jpg/1280px-Marigold_Flowers_as_garland_in_India.jpg",
    alt: "Fresh orange Indian marigold garlands woven together for traditional wedding decor",
    caption: "Hand-strung Genda Phool Garlands",
    sourceLabel: "Wikimedia Commons (Marigold flowers as garland in India)",
    objectPosition: "50% 50%",
  },
  receptionTable: {
    url: "https://thumb.wikimedia.org/wikipedia/commons/thumb/d/d1/Legant_table_setting_with_white_floral_centerpiece.jpg/1280px-Legant_table_setting_with_white_floral_centerpiece.jpg",
    alt: "Formal wedding reception dining table dressed with ivory linen, crystal glassware, and floral centerpiece",
    caption: "Reception Banquet & Floral Centerpiece",
    sourceLabel: "Wikimedia Commons (Table setting with floral centerpiece)",
    objectPosition: "50% 55%",
  },
} as const satisfies Record<string, WeddingPhotoAsset>;

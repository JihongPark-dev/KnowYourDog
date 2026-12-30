/**
 * One answer for a screen: may this user open this thing right now, and if not, why (D-037)? Built on the
 * table in ./plan.ts so screens never decide free vs premium on their own. Pure.
 */
import { access, scansLeftToday, type Feature, type Tier } from './plan';

export type GateReason =
  | 'premium' // premium only: show the upgrade note
  | 'quota' // used up today's free scans
  | 'not_today' // a daily-drip item other than today's
  | 'not_featured'; // a recipe other than the current featured one

export interface Gate {
  open: boolean;
  reason?: GateReason;
  /** breed_scan: scans left today (Infinity for premium). */
  left?: number;
}

export interface GateContext {
  /** breed_scan: local dates (YYYY-MM-DD) of past scans, and today's local date. */
  scanDays?: string[];
  today?: string;
  /** 'daily' features: is this the item picked for today? (default true: the screen shows today's item) */
  isToday?: boolean;
  /** 'featured' features: is this the current featured item? (default true) */
  isFeatured?: boolean;
}

export function gate(tier: Tier, feature: Feature, ctx: GateContext = {}): Gate {
  switch (access(tier, feature)) {
    case 'full':
      return feature === 'breed_scan' ? { open: true, left: Infinity } : { open: true };
    case 'locked':
      return { open: false, reason: 'premium' };
    case 'daily':
      return ctx.isToday === false ? { open: false, reason: 'not_today' } : { open: true };
    case 'featured':
      return ctx.isFeatured === false ? { open: false, reason: 'not_featured' } : { open: true };
    case 'limited': {
      const left = scansLeftToday(tier, ctx.scanDays ?? [], ctx.today ?? '');
      return left > 0 ? { open: true, left } : { open: false, reason: 'quota', left: 0 };
    }
  }
}

/** Thrown by the data layer when a free user tries to add premium-only data (a second dog, a saved card, ...). */
export class PremiumRequired extends Error {
  constructor(public feature: Feature) {
    super(`premium required: ${feature}`);
    this.name = 'PremiumRequired';
  }
}

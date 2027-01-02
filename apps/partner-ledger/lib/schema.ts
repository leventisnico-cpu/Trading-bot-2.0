import { bigint, boolean, check, date, index, integer, pgTable, primaryKey, text, timestamp } from "drizzle-orm/pg-core";
import { sql } from "drizzle-orm";

const at = (name: string) => timestamp(name, { withTimezone: true });

// --- Tables used by the better-auth library ---

export const user = pgTable("user", {
  id: text("id").primaryKey(),
  name: text("name").notNull(),
  email: text("email").notNull().unique(),
  emailVerified: boolean("email_verified").notNull().default(false),
  image: text("image"),
  createdAt: at("created_at").notNull().defaultNow(),
  updatedAt: at("updated_at").notNull().defaultNow(),
});

export const session = pgTable("session", {
  id: text("id").primaryKey(),
  token: text("token").notNull().unique(),
  userId: text("user_id").notNull().references(() => user.id, { onDelete: "cascade" }),
  expiresAt: at("expires_at").notNull(),
  ipAddress: text("ip_address"),
  userAgent: text("user_agent"),
  createdAt: at("created_at").notNull().defaultNow(),
  updatedAt: at("updated_at").notNull().defaultNow(),
});

export const account = pgTable("account", {
  id: text("id").primaryKey(),
  accountId: text("account_id").notNull(),
  providerId: text("provider_id").notNull(),
  userId: text("user_id").notNull().references(() => user.id, { onDelete: "cascade" }),
  accessToken: text("access_token"),
  refreshToken: text("refresh_token"),
  idToken: text("id_token"),
  accessTokenExpiresAt: at("access_token_expires_at"),
  refreshTokenExpiresAt: at("refresh_token_expires_at"),
  scope: text("scope"),
  password: text("password"),
  createdAt: at("created_at").notNull().defaultNow(),
  updatedAt: at("updated_at").notNull().defaultNow(),
});

export const verification = pgTable("verification", {
  id: text("id").primaryKey(),
  identifier: text("identifier").notNull(),
  value: text("value").notNull(),
  expiresAt: at("expires_at").notNull(),
  createdAt: at("created_at").notNull().defaultNow(),
  updatedAt: at("updated_at").notNull().defaultNow(),
});

export const rateLimit = pgTable("rate_limit", {
  id: text("id").primaryKey(),
  key: text("key").notNull().unique(),
  count: integer("count").notNull(),
  lastRequest: bigint("last_request", { mode: "number" }).notNull(),
});

// --- The ledger. One install holds one business, so `business` has a single row. ---

export const business = pgTable(
  "business",
  {
    id: integer("id").primaryKey().default(1),
    name: text("name").notNull(),
    currency: text("currency").notNull(),
    timeZone: text("time_zone").notNull(),
  },
  (t) => [check("one_business", sql`${t.id} = 1`)],
);

// Partners exist from setup, so expenses can include someone who has not logged in yet.
export const member = pgTable("member", {
  id: integer("id").primaryKey().generatedAlwaysAsIdentity(),
  name: text("name").notNull(),
  isOwner: boolean("is_owner").notNull().default(false),
  userId: text("user_id").unique().references(() => user.id),
  inviteHash: text("invite_hash").unique(),
  inviteExpiresAt: at("invite_expires_at"),
});

export const expense = pgTable(
  "expense",
  {
    id: integer("id").primaryKey().generatedAlwaysAsIdentity(),
    description: text("description").notNull(),
    cents: integer("cents").notNull(),
    spentOn: date("spent_on", { mode: "string" }).notNull(),
    paidBy: integer("paid_by").notNull().references(() => member.id),
    addedBy: integer("added_by").notNull().references(() => member.id),
    createdAt: at("created_at").notNull().defaultNow(),
  },
  (t) => [index("expense_spent_on").on(t.spentOn), check("expense_positive", sql`${t.cents} > 0`)],
);

export const expenseShare = pgTable(
  "expense_share",
  {
    expenseId: integer("expense_id").notNull().references(() => expense.id, { onDelete: "cascade" }),
    memberId: integer("member_id").notNull().references(() => member.id),
    cents: integer("cents").notNull(),
  },
  (t) => [primaryKey({ columns: [t.expenseId, t.memberId] })],
);

// Money handed from one partner to another to settle a given month (YYYY-MM).
export const repayment = pgTable(
  "repayment",
  {
    id: integer("id").primaryKey().generatedAlwaysAsIdentity(),
    month: text("month").notNull(),
    fromId: integer("from_id").notNull().references(() => member.id),
    toId: integer("to_id").notNull().references(() => member.id),
    cents: integer("cents").notNull(),
    recordedBy: integer("recorded_by").notNull().references(() => member.id),
    createdAt: at("created_at").notNull().defaultNow(),
  },
  (t) => [index("repayment_month").on(t.month), check("repayment_positive", sql`${t.cents} > 0`)],
);

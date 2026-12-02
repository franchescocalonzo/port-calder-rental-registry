import { z } from "zod";

/** Format checks for the sign-in form. The server decides whether the credentials are right. */
export const loginSchema = z.object({
  username: z.string().trim().min(1, "Enter your username."),
  password: z.string().min(1, "Enter your password."),
});

export type LoginFormValues = z.infer<typeof loginSchema>;

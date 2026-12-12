import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, Save, UserCircle } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { authApi, getErrorMessage } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert } from "@/components/ui/alert";

const profileSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters."),
  target_role: z.string().min(2, "Target role is required."),
  preferred_skills_csv: z.string(),
});

type ProfileForm = z.infer<typeof profileSchema>;

export function ProfilePage() {
  const { user, setUser } = useAuth();
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProfileForm>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      full_name: user?.full_name || "",
      target_role: user?.target_role || "",
      preferred_skills_csv: (user?.preferred_skills || []).join(", "),
    },
  });

  const onSubmit = async (values: ProfileForm) => {
    setSavedMsg(null);
    setError(null);
    try {
      const skills = values.preferred_skills_csv
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const updated = await authApi.updateMe({
        full_name: values.full_name,
        target_role: values.target_role,
        preferred_skills: skills,
      });
      setUser(updated);
      setSavedMsg("Profile updated successfully.");
    } catch (err) {
      setError(getErrorMessage(err, "Failed to update profile."));
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">User Profile</h1>
        <p className="text-sm text-muted-foreground">Manage your candidate identity and target role preferences.</p>
      </div>

      {savedMsg && <Alert variant="success">{savedMsg}</Alert>}
      {error && <Alert variant="error">{error}</Alert>}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <UserCircle className="h-5 w-5 text-primary" />
            Account Information
          </CardTitle>
          <CardDescription>
            Signed in as {user?.email} · Joined {formatDateTime(user?.created_at)}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-1">
              <Label htmlFor="prof-name">Full Name</Label>
              <Input id="prof-name" {...register("full_name")} />
              {errors.full_name && <p className="text-xs text-destructive">{errors.full_name.message}</p>}
            </div>

            <div className="space-y-1">
              <Label htmlFor="prof-role">Target Role</Label>
              <Input id="prof-role" {...register("target_role")} />
              {errors.target_role && <p className="text-xs text-destructive">{errors.target_role.message}</p>}
            </div>

            <div className="space-y-1">
              <Label htmlFor="prof-skills">Preferred Skills (comma-separated)</Label>
              <Input id="prof-skills" placeholder="Python, FastAPI, PyTorch, React, Docker" {...register("preferred_skills_csv")} />
            </div>

            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              Save Changes
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}

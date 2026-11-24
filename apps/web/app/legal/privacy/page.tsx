import { LegalPage } from "@/components/legal-page";

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy Policy">
      <h2 className="text-lg font-semibold">What we store</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>Account data: email, name, sign-in records.</li>
        <li>Your profile and resume, application answers, and application history.</li>
        <li>Phone number and SMS consent record (text version, time, IP address, user agent).</li>
        <li>Job-site account passwords, stored encrypted and never shown to AI models.</li>
      </ul>
      <h2 className="text-lg font-semibold">How it is used</h2>
      <p>
        Only to find jobs, prepare and submit applications you approve, and notify you. Profile
        text is sent to the configured AI provider to tailor resumes and draft answers. We do not
        sell your data or share your phone number with third parties for marketing.
      </p>
      <h2 className="text-lg font-semibold">Your choices</h2>
      <p>
        You can export or delete your data from Settings, and reply STOP to end text messages.
      </p>
    </LegalPage>
  );
}

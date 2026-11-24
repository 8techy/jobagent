import Link from "next/link";
import { LegalPage } from "@/components/legal-page";
import { SMS_CONSENT_TEXT, SMS_CONSENT_VERSION } from "@/lib/consent";

export default function SmsConsentPage() {
  return (
    <LegalPage title="SMS notifications: how opt-in works">
      <p>
        jobagent can text you when it needs your input on a job application. Texting is optional:
        you can use the web app and browser notifications instead.
      </p>
      <h2 className="text-lg font-semibold">How you opt in</h2>
      <ol className="list-decimal space-y-1 pl-5">
        <li>In Settings, enter your mobile number and confirm it with a one-time code.</li>
        <li>Check the consent box (unchecked by default), which reads:</li>
      </ol>
      <blockquote className="border-l-4 border-border pl-3 italic" data-version={SMS_CONSENT_VERSION}>
        {SMS_CONSENT_TEXT}
      </blockquote>
      <ol start={3} className="list-decimal space-y-1 pl-5">
        <li>We text you a confirmation. Texts start only after you reply YES or START.</li>
      </ol>
      <h2 className="text-lg font-semibold">Message types</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>Daily digest: &ldquo;7 new matches today. Reply PREP 31 to start one.&rdquo;</li>
        <li>Question: &ldquo;[Q12] Why this company? Draft: … Reply OK 12, EDIT 12 &lt;text&gt; or SKIP 12.&rdquo;</li>
        <li>Needs you: &ldquo;Your application is waiting on a CAPTCHA. Open: &lt;link&gt;.&rdquo;</li>
        <li>Ready to submit: &ldquo;Reply YES 12 to submit or NO 12.&rdquo;</li>
        <li>Submitted: &ldquo;Submitted. Confirmation saved.&rdquo;</li>
      </ul>
      <h2 className="text-lg font-semibold">Opting out and help</h2>
      <p>
        Reply STOP at any time to stop all texts, START to resume, or HELP for help. Quiet hours
        (default 10pm–8am in your time zone) and a 30-messages-per-day cap apply.
      </p>
      <p>
        <Link className="underline" href="/legal/terms">Terms</Link> ·{" "}
        <Link className="underline" href="/legal/privacy">Privacy Policy</Link>
      </p>
    </LegalPage>
  );
}

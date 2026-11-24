import { LegalPage } from "@/components/legal-page";

export default function TermsPage() {
  return (
    <LegalPage title="Terms of Service">
      <p>
        jobagent helps you find job postings, tailor your resume from facts you provide, draft
        answers for your review, and fill out applications. You approve every submission
        individually; jobagent never submits an application without your explicit approval.
      </p>
      <h2 className="text-lg font-semibold">Your responsibilities</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>The information in your profile is accurate and yours to share.</li>
        <li>You review what will be submitted before approving it.</li>
        <li>You comply with the terms of the job sites and employers you apply to.</li>
      </ul>
      <h2 className="text-lg font-semibold">Text messages</h2>
      <p>
        SMS is optional and opt-in. See the SMS consent page for message types, frequency, and how
        to reply STOP or HELP.
      </p>
      <h2 className="text-lg font-semibold">No guarantees</h2>
      <p>The service is provided as-is. jobagent does not guarantee interviews or offers.</p>
    </LegalPage>
  );
}

import Link from "next/link";

export default function NotFound() {
  return (
    <>
      <h1>Page not found</h1>
      <p className="mt-3">
        <Link href="/" className="underline">
          Go to the overview
        </Link>
      </p>
    </>
  );
}

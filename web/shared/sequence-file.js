export const sequenceTypes = ".pdf,application/pdf,.fasta,.fa,.fna,.txt";

export async function readSequenceFile(file) {
  if (!file.size) throw new Error("This file is empty.");
  if (file.size > 4 * 1024 * 1024) throw new Error("Choose a file up to 4 MB.");
  if (file.type !== "application/pdf" && !/\.pdf$/i.test(file.name)) return file.text();
  const response = await fetch("/api/sequence-pdf", {
    method: "POST", headers: {"Content-Type": "application/pdf"}, body: file,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok || !data?.fasta_text)
    throw new Error(data?.message || "PDF import unavailable. Try the original FASTA file.");
  return data.fasta_text;
}

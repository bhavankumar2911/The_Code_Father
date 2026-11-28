import { PostsAndComments } from "@/components/PostsAndComments";

export default function PostsPage() {
  return (
    <>
      <h1 className="px-4 pt-4 text-xl font-semibold">Beiträge & Kommentare</h1>
      <PostsAndComments />
    </>
  );
}

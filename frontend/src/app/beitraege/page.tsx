import { PageHeader } from "@/components/PageHeader";
import { PostsAndComments } from "@/components/PostsAndComments";

export default function PostsPage() {
  return (
    <>
      <PageHeader title="Posts & comments" subtitle="What went out, and what people are saying." />
      <PostsAndComments />
    </>
  );
}

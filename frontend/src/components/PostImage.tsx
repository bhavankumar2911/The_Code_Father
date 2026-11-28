"use client";

import { useState } from "react";
import { imageSrc, imageStyle } from "@/lib/api";

export function PostImage({ url, alt }: { url: string; alt: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return (
      <div className="flex aspect-[4/5] w-full items-center justify-center bg-sand text-sm text-mocha">
        Image unavailable
      </div>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={imageSrc(url)} style={imageStyle(url)} alt={alt} onError={() => setFailed(true)} className="aspect-[4/5] w-full object-cover" />
  );
}

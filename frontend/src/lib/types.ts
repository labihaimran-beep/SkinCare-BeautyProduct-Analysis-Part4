export type Privacy = "public" | "unlisted" | "private";
export type PostStatus = "scheduled" | "pending" | "success" | "failed";

export interface User { id: number; email: string; name: string }
export interface Token { access_token: string; user: User }
export interface ImageItem { id: number; filename: string; angle: string; size: number; url: string | null }
export interface Project {
  id: number; name: string; brand: string; category: string; product_url: string; title: string;
  description: string; tags: string[]; images: ImageItem[]; video_count: number; created_at: string; updated_at: string;
}
export interface Video {
  id: number; project_id: number | null; project_name: string | null; title: string; description: string;
  tags: string[]; privacy: Privacy; category_id: string; made_for_kids: boolean; filename: string;
  content_type: string; size: number; playback_url: string | null; thumbnail_url: string | null;
  active_post_status: PostStatus | null; created_at: string;
}
export interface Post {
  id: number; video_id: number | null; video_title: string; title: string; description: string; tags: string[];
  privacy: Privacy; status: PostStatus; scheduled_at: string; next_run_at: string; attempts: number;
  max_attempts: number; last_error: string | null; warning: string | null; youtube_video_id: string | null;
  youtube_url: string | null; published_at: string | null; thumbnail_url: string | null; created_at: string;
}
export interface Channel { channel_id: string; title: string; thumbnail: string; status: string; connected_at: string }
export interface YouTubeStatus { mode: "mock" | "real"; connected: boolean; channel: Channel | null }
export interface Dashboard {
  counts: Record<PostStatus, number>; totals: { projects: number; videos: number; images: number };
  youtube: YouTubeStatus; upcoming: Post[]; recent_published: Post[]; recent_failed: Post[];
}

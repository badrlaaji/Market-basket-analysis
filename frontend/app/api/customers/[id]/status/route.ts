import { isCrossSite } from "@/lib/crossSite";
import { forwardPost } from "@/lib/fastapi";

/** Browser → Next.js → FastAPI POST /customers/{id}/status: what the merchant did. */
export async function POST(
  request: Request,
  { params }: RouteContext<"/api/customers/[id]/status">,
) {
  if (isCrossSite(request)) {
    return Response.json({ detail: "Actions come from this site only." }, { status: 403 });
  }
  const { id } = await params;
  if (!/^\d{1,9}$/.test(id)) {
    return Response.json({ detail: "A customer number has digits only." }, { status: 422 });
  }
  return forwardPost(request, `/customers/${id}/status`);
}

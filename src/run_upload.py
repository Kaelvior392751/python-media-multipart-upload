from media_upload import InfraiStorage, MediaUploadRequest, build_upload_plan


def main() -> None:
    request = MediaUploadRequest("creator-media", "reels/launch.mp4", 21_000_000)
    plan = build_upload_plan(request, InfraiStorage())
    print({"upload_id": plan.upload_id, "parts": list(plan.part_numbers), "key": plan.key})


if __name__ == "__main__":
    main()

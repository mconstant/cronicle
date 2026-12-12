# Promote and recover the tested container

The Publish container workflow builds one multi-platform OCI image in a disposable loopback registry. The build labels both platform images with the source repository and checked-out revision. Its recorded index digest must match the exact raw manifest read back from that registry. CI selects the single linux/amd64 and linux/arm64 child descriptor and runs the original container and Watch-independent CLI smoke suites on those exact child digests.

All jobs require the existing reusable quality workflow where applicable. The tag version preflight still runs before any registry setup. On a pull request the hosted runner exercises digest-preserving promotion and recovery entirely within its ephemeral registry. A successful PR run is evidence of that rehearsal. External publication remains subject to the existing default-branch or tag policy. GitHub releases still require their separate published-image smoke check and Watch result.

For the default branch, the SHA tag is immutable and latest can move to the verified digest while the branch still points to that source. A release tag can be created once and a retry can verify the same digest. A different digest under an existing immutable tag aborts. If rebuilding a published revision produces different bytes, use a new release identifier after normal review. The workflow serializes publication workflows; PR registries are independent. A partial multi-alias publication can leave the immutable SHA published before latest changes. Verify the existing digest and finish only the outstanding authorized alias. Retain package access and the digest in release evidence.

## Reproduce the registry rehearsal

On a disposable Linux Docker host with Buildx, QEMU arm64 support, Python 3.12, skopeo, jq and network access, run the **Start disposable registry** through **Rehearse promotion and rollback in the local registry** steps in [container.yml](../.github/workflows/container.yml). Outside Actions export the generated CANDIDATE_DIGEST, AMD64_IMAGE and ARM64_IMAGE variables locally. The Gherkin steps read the real image index, use skopeo copy with all manifests and digest preservation, and read the promoted alias back independently. The local predecessor is the digest referenced by release v1.13.0. Tests fetch that public predecessor by digest and exercise an immutable alias collision with a different candidate.

Download the run artifact named `cronicle-oci-receipt-RUN-ATTEMPT` within 14 days. It contains the raw index plus a JSON receipt with checked-out source SHA and PR head, both tested child manifest digests, previous and restored alias digests, and synthetic record identity before and after recovery. On a pull request the source SHA identifies GitHub's tested merge commit.

Review the release run's **Build container** log for both tested platform descriptors and its job summary for the OCI index and source commit. The rollback scenario writes a synthetic observation to a fresh named volume with the predecessor, switches to the candidate, reads the record, restores the predecessor's exact digest and reads the record again. The volume belongs to the rehearsal and is removed on exit.

## Recover an installation

1. Record the currently running and previous verified image digests, configuration and data volume.
2. Stop writers. Take a consistent backup of the data volume and check that the backup restores to a separate volume before a schema-changing upgrade.
3. Replace the container using the previous verified image digest and the intended volume. Verify the CLI version, status and an expected persisted record. Resume writers after verification.
4. If the previous reader cannot handle a schema change, keep the current volume for investigation and recover the compatible backup into a separate volume. Account for writes after the backup. Changing application bytes cannot reverse a data migration.

The CI rehearsal covers the source revisions and stored inputs recorded in its run. See [Skopeo copy options](https://github.com/containers/skopeo/blob/main/docs/skopeo-copy.1.md) and [Docker's local registry guidance](https://docs.docker.com/build/ci/github-actions/local-registry/).

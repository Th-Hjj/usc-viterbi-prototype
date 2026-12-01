"""Blockout generator for a district; Tools/city/build_blockout.py is the command line.

    constants     road classes, colours, dimensions shared by stages
    model         the records handed from one stage to the next
    geometry      plan geometry helpers
    mesh          triangle meshes and the shapes added to them
    inputs        read the district's files
    overrides     proposed.json, placements.json and landmarks.json
    sections      cross-section templates: band widths as offsets from the centreline
    network       corridors and side roads as plan shapes
    junctions     junction zones, kerb returns, forks, approaches and their lane uses
    stations      bus stop islands
    ground        the partition of the square into kinds of ground, in plan
    crossings     pedestrian crossings and their stripes
    kerbs         three-sided ramps at crossings and kerb stones, in plan
    surface       the ground built as one surface without cracks, and its height at any point
    markings      lane lines, stop lines, arrows, hatching
    buildings     footprints, facades, podium and tower massing
    props         street furniture placed by rule
    fountain      the placeholder fountain
    ride_surface  the report on the ground and the sample points to check it with
    test_sites    places for scripted ride tests
    output        blockout.json, ride_surface.json, the plan drawing, the printed summary
    pipeline      the stages in order
"""

import { useEffect, useRef, useState } from 'react'
import * as d3 from 'd3'

const TaxonomyView = ({ data }) => {
    const svgRef = useRef(null)
    const containerRef = useRef(null)
    const [path, setPath] = useState([]) // Breadcrumb path

    useEffect(() => {
        if (!data || !svgRef.current || !containerRef.current) return

        const container = containerRef.current
        const width = container.clientWidth
        const height = container.clientHeight
        const radius = Math.min(width, height) / 2 - 20

        const svg = d3.select(svgRef.current)
            .attr("viewBox", [-width / 2, -height / 2, width, height])
            .style("font", "10px sans-serif")

        svg.selectAll("*").remove()

        // Prepare data
        const root = d3.hierarchy(data)
            .sum(d => d.value || 0)
            .sort((a, b) => b.value - a.value)

        // Partition layout: x=angle, y=depth (normalized 0..1 if no size, or 0..radius if size)
        // We use default [0,1] domain for x, and map y to radius manually for better control
        const partition = d3.partition()
            .size([2 * Math.PI, root.height + 1])

        partition(root)

        // Initial state - MUST be set before drawing arcs
        root.each(d => d.current = d)

        // Arc generator
        const arc = d3.arc()
            .startAngle(d => d.x0)
            .endAngle(d => d.x1)
            .padAngle(d => Math.min((d.x1 - d.x0) / 2, 0.005))
            .padRadius(radius / 2)
            .innerRadius(d => d.y0 * (radius / (root.height + 1)))
            .outerRadius(d => Math.max(d.y0 * (radius / (root.height + 1)), d.y1 * (radius / (root.height + 1)) - 1))

        // Color palette
        const color = d3.scaleOrdinal(d3.quantize(d3.interpolateRainbow, data.children.length + 1))

        // Draw arcs
        const pathGroup = svg.append("g")

        pathGroup.selectAll("path")
            .data(root.descendants().filter(d => d.depth))
            .join("path")
            .attr("fill", d => {
                while (d.depth > 1) d = d.parent
                return color(d.data.name)
            })
            .attr("fill-opacity", d => arcVisible(d.current) ? (d.children ? 0.6 : 0.4) : 0)
            .attr("pointer-events", d => arcVisible(d.current) ? "auto" : "none")
            .attr("d", d => arc(d.current))
            .style("cursor", "pointer")
            .on("click", clicked)
            .append("title")
            .text(d => `${d.ancestors().map(d => d.data.name).reverse().join("/")}\n${d.value}`)

        const labelGroup = svg.append("g")
            .attr("pointer-events", "none")
            .attr("text-anchor", "middle")
            .style("user-select", "none")

        labelGroup.selectAll("text")
            .data(root.descendants().filter(d => d.depth && (d.y0 + d.y1) / 2 * (d.x1 - d.x0) > 10))
            .join("text")
            .attr("transform", d => labelTransform(d.current))
            .attr("dy", "0.35em")
            .attr("opacity", d => +labelVisible(d.current))
            .text(d => d.data.name)

        const parent = svg.append("circle")
            .datum(root)
            .attr("r", radius)
            .attr("fill", "none")
            .attr("pointer-events", "all")
            .on("click", clicked)

        function clicked(event, p) {
            parent.datum(p.parent || root)

            root.each(d => d.target = {
                x0: Math.max(0, Math.min(1, (d.x0 - p.x0) / (p.x1 - p.x0))) * 2 * Math.PI,
                x1: Math.max(0, Math.min(1, (d.x1 - p.x0) / (p.x1 - p.x0))) * 2 * Math.PI,
                y0: Math.max(0, d.y0 - p.depth),
                y1: Math.max(0, d.y1 - p.depth)
            })

            const t = pathGroup.transition().duration(750)

            pathGroup.selectAll("path")
                .transition(t)
                .tween("data", d => {
                    const i = d3.interpolate(d.current, d.target)
                    return t => d.current = i(t)
                })
                .filter(function (d) {
                    return +this.getAttribute("fill-opacity") || arcVisible(d.target)
                })
                .attr("fill-opacity", d => arcVisible(d.target) ? (d.children ? 0.6 : 0.4) : 0)
                .attr("pointer-events", d => arcVisible(d.target) ? "auto" : "none")
                .attrTween("d", d => () => arc(d.current))

            labelGroup.selectAll("text")
                .transition(t)
                .attr("opacity", d => +labelVisible(d.target))
                .attrTween("transform", d => () => labelTransform(d.current))

            // Update breadcrumb
            const newPath = p.ancestors().reverse().map(d => d.data.name)
            setPath(newPath)
        }

        function arcVisible(d) {
            // y is depth here (0, 1, 2...)
            // Show if depth >= 1 (hide root) and depth <= 3 (show 3 layers deep from current root)
            return d && d.y1 <= 3 && d.y0 >= 1 && d.x1 > d.x0
        }

        function labelVisible(d) {
            return d && d.y1 <= 3 && d.y0 >= 1 && (d.y1 - d.y0) * (d.x1 - d.x0) > 0.03
        }

        function labelTransform(d) {
            const x = (d.x0 + d.x1) / 2 * 180 / Math.PI
            const y = (d.y0 + d.y1) / 2 * (radius / (root.height + 1))
            return `rotate(${x - 90}) translate(${y},0) rotate(${x < 180 ? 0 : 180})`
        }

    }, [data])

    return (
        <div className="vis-container" ref={containerRef}>
            <div className="vis-header">
                <h2>Taxonomy Design Space</h2>
                <p style={{ fontSize: '0.9rem', color: '#666' }}>
                    {path.length > 0 ? path.join(" > ") : "Click segments to zoom in. Center click to zoom out."}
                </p>
            </div>
            <div style={{ flex: 1, minHeight: 0 }}>
                <svg ref={svgRef} width="100%" height="100%" />
            </div>
        </div>
    )
}

export default TaxonomyView

import { useEffect, useRef, useState } from 'react'
import * as d3 from 'd3'

const NetworkView = ({ data }) => {
    const svgRef = useRef(null)
    const containerRef = useRef(null)
    const [minPMI, setMinPMI] = useState(1.0)
    const [chargeStrength, setChargeStrength] = useState(-400)
    const [selectedNode, setSelectedNode] = useState(null)

    useEffect(() => {
        if (!data || !svgRef.current || !containerRef.current) return

        const container = containerRef.current
        const width = container.clientWidth
        const height = container.clientHeight

        const svg = d3.select(svgRef.current)
        svg.selectAll("*").remove()

        // Filter links: only show edges with PMI >= minPMI
        const links = data.links
            .filter(d => d.pmi && d.pmi >= minPMI)
            .map(d => ({ ...d }))

        // Filter nodes: only keep nodes that have at least one link after filtering
        const connectedNodeIds = new Set()
        links.forEach(l => {
            connectedNodeIds.add(l.source)
            connectedNodeIds.add(l.target)
        })

        const nodes = data.nodes
            .filter(d => connectedNodeIds.has(d.id))
            .map(d => ({ ...d }))

        if (nodes.length === 0) {
            svg.append("text")
                .attr("x", width / 2)
                .attr("y", height / 2)
                .attr("text-anchor", "middle")
                .attr("fill", "#999")
                .text("No edges meet the PMI threshold. Lower the threshold to see more connections.")
            return
        }

        // Color scale for groups
        const color = d3.scaleOrdinal(d3.schemeTableau10)

        // Edge width scale based on PMI
        const pmiExtent = d3.extent(links, d => d.pmi)
        const edgeWidthScale = d3.scaleLinear()
            .domain(pmiExtent)
            .range([1, 8])

        // Create link force with distance inversely proportional to PMI
        // Higher PMI = shorter distance = nodes pulled closer together
        const linkForce = d3.forceLink(links)
            .id(d => d.id)
            .distance(d => {
                // Inverse relationship: higher PMI = shorter distance
                const maxPMI = pmiExtent[1]
                const minPMI = pmiExtent[0]
                const normalized = (d.pmi - minPMI) / (maxPMI - minPMI)
                return 50 + (1 - normalized) * 200 // Range: 50-250
            })
            .strength(d => {
                // Stronger links for higher PMI
                const maxPMI = pmiExtent[1]
                const minPMI = pmiExtent[0]
                const normalized = (d.pmi - minPMI) / (maxPMI - minPMI)
                return 0.5 + normalized * 0.5 // Range: 0.5-1.0
            })

        // Simulation with PMI-based clustering
        const simulation = d3.forceSimulation(nodes)
            .force("link", linkForce)
            .force("charge", d3.forceManyBody().strength(chargeStrength))
            .force("center", d3.forceCenter(width / 2, height / 2))
            .force("collide", d3.forceCollide().radius(d => Math.sqrt(d.val) * 2 + 10))
            .force("x", d3.forceX(width / 2).strength(0.05))
            .force("y", d3.forceY(height / 2).strength(0.05))

        // Zoom
        const g = svg.append("g")

        const zoom = d3.zoom()
            .scaleExtent([0.1, 4])
            .on("zoom", (event) => {
                g.attr("transform", event.transform)
            })

        svg.call(zoom)

        // Links - width encoded by PMI
        const link = g.append("g")
            .attr("stroke", "#999")
            .attr("stroke-opacity", 0.6)
            .selectAll("line")
            .data(links)
            .join("line")
            .attr("stroke-width", d => edgeWidthScale(d.pmi))
            .append("title")
            .text(d => `PMI: ${d.pmi.toFixed(2)}`)

        // Nodes
        const node = g.append("g")
            .attr("stroke", "#fff")
            .attr("stroke-width", 1.5)
            .selectAll("circle")
            .data(nodes)
            .join("circle")
            .attr("r", d => Math.sqrt(d.val) * 2 + 2)
            .attr("fill", d => color(d.group))
            .attr("cursor", "pointer")
            .call(drag(simulation))
            .on("click", (event, d) => {
                setSelectedNode(d)
                event.stopPropagation()
            })

        // Click background to deselect
        svg.on("click", () => setSelectedNode(null))

        node.append("title")
            .text(d => `${d.id}\nFrequency: ${d.val}\nCommunity: ${d.group}`)

        // Labels - show for larger nodes
        const label = g.append("g")
            .selectAll("text")
            .data(nodes)
            .join("text")
            .text(d => d.id)
            .attr("font-size", 10)
            .attr("dx", 12)
            .attr("dy", 4)
            .attr("fill", "#333")
            .style("pointer-events", "none")
            .style("opacity", d => d.val > 20 ? 1 : 0)

        simulation.on("tick", () => {
            link.select(function () { return this.parentNode })
                .attr("x1", d => d.source.x)
                .attr("y1", d => d.source.y)
                .attr("x2", d => d.target.x)
                .attr("y2", d => d.target.y)

            node
                .attr("cx", d => d.x)
                .attr("cy", d => d.y)

            label
                .attr("x", d => d.x)
                .attr("y", d => d.y)
        })

        function drag(simulation) {
            function dragstarted(event) {
                if (!event.active) simulation.alphaTarget(0.3).restart()
                event.subject.fx = event.subject.x
                event.subject.fy = event.subject.y
            }

            function dragged(event) {
                event.subject.fx = event.x
                event.subject.fy = event.y
            }

            function dragended(event) {
                if (!event.active) simulation.alphaTarget(0)
                event.subject.fx = null
                event.subject.fy = null
            }

            return d3.drag()
                .on("start", dragstarted)
                .on("drag", dragged)
                .on("end", dragended)
        }

    }, [data, minPMI, chargeStrength])

    return (
        <div style={{ display: 'flex', width: '100%', height: '100%' }}>
            <div className="vis-container" ref={containerRef} style={{ flex: 1 }}>
                <div className="vis-header">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
                        <h2>Co-occurrence Network (PMI-based)</h2>
                        <div style={{ display: 'flex', gap: '15px', alignItems: 'center', flexWrap: 'wrap' }}>
                            <label style={{ fontSize: '0.9rem' }}>
                                Min PMI: {minPMI.toFixed(1)}
                                <input
                                    type="range"
                                    min="0"
                                    max="5"
                                    step="0.1"
                                    value={minPMI}
                                    onChange={e => setMinPMI(Number(e.target.value))}
                                    style={{ marginLeft: '5px', width: '100px' }}
                                />
                            </label>
                            <label style={{ fontSize: '0.9rem' }}>
                                Repulsion: {chargeStrength}
                                <input
                                    type="range"
                                    min="-1000"
                                    max="-50"
                                    value={chargeStrength}
                                    onChange={e => setChargeStrength(Number(e.target.value))}
                                    style={{ marginLeft: '5px', width: '100px' }}
                                />
                            </label>
                        </div>
                    </div>
                    <p style={{ fontSize: '0.9rem', color: '#666' }}>
                        Edge width encodes PMI strength. High-PMI pairs are pulled closer together. Only showing edges with PMI ≥ {minPMI.toFixed(1)}.
                    </p>
                </div>
                <div style={{ flex: 1, minHeight: 0 }}>
                    <svg ref={svgRef} width="100%" height="100%" style={{ cursor: 'grab' }} />
                </div>
            </div>
            {selectedNode && (
                <div style={{
                    width: '300px',
                    borderLeft: '1px solid #e2e8f0',
                    padding: '1rem',
                    background: 'white',
                    overflowY: 'auto'
                }}>
                    <h3 style={{ marginTop: 0 }}>{selectedNode.id}</h3>
                    <p><strong>Frequency:</strong> {selectedNode.val}</p>
                    <p><strong>Community:</strong> {selectedNode.group}</p>
                    <p><strong>Top Related Tags (by PMI):</strong></p>
                    <ul style={{ paddingLeft: '20px', fontSize: '0.9rem' }}>
                        {data.links
                            .filter(l => (l.source === selectedNode.id || l.target === selectedNode.id) && l.pmi >= minPMI)
                            .sort((a, b) => b.pmi - a.pmi)
                            .slice(0, 10)
                            .map((l, i) => {
                                const partner = l.source === selectedNode.id ? l.target : l.source
                                return (
                                    <li key={i}>
                                        {partner} (PMI: {l.pmi.toFixed(2)}, Count: {l.value})
                                    </li>
                                )
                            })
                        }
                    </ul>
                </div>
            )}
        </div>
    )
}

export default NetworkView

"""Scraping API endpoints."""
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc

from app.core.database import get_db
from app.models import (
    Dealer,
    ScrapingLog,
    ScrapingStatus,
    ScrapingType,
    DealerInventory,
    Vehicle
)
from app.services.scraping import ScrapingService

router = APIRouter()


@router.post("/trigger/{dealer_id}")
async def trigger_scraping(
    dealer_id: int,
    scraping_type: ScrapingType = ScrapingType.INVENTORY_LIST,
    target_make: Optional[str] = None,
    target_model: Optional[str] = None,
    target_vin: Optional[str] = None,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db)
):
    """Trigger scraping job for a specific dealer."""
    # Verify dealer exists and is active
    dealer = db.query(Dealer).filter(
        and_(
            Dealer.id == dealer_id,
            Dealer.is_active == True,
            Dealer.scraping_enabled == True
        )
    ).first()

    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Active dealer with ID {dealer_id} not found or scraping disabled"
        )

    # Check if there's already a running job for this dealer
    running_job = db.query(ScrapingLog).filter(
        and_(
            ScrapingLog.dealer_id == dealer_id,
            ScrapingLog.status.in_([ScrapingStatus.PENDING, ScrapingStatus.RUNNING])
        )
    ).first()

    if running_job:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Scraping job already running for dealer {dealer_id}"
        )

    # Create scraping log entry
    job_id = f"scrape_{dealer_id}_{datetime.utcnow().timestamp()}"
    scraping_log = ScrapingLog(
        dealer_id=dealer_id,
        job_id=job_id,
        scraping_type=scraping_type,
        status=ScrapingStatus.PENDING,
        target_make=target_make,
        target_model=target_model,
        target_vin=target_vin,
        created_at=datetime.utcnow()
    )

    db.add(scraping_log)
    db.commit()

    # Queue the scraping task (will be implemented with Celery)
    # For now, we'll use BackgroundTasks as a placeholder
    scraping_service = ScrapingService(db)
    background_tasks.add_task(
        scraping_service.scrape_dealer,
        dealer_id=dealer_id,
        job_id=job_id,
        scraping_type=scraping_type,
        target_make=target_make,
        target_model=target_model,
        target_vin=target_vin
    )

    return {
        "status": "queued",
        "job_id": job_id,
        "dealer": dealer.name,
        "scraping_type": scraping_type.value,
        "message": "Scraping job queued successfully"
    }


@router.post("/trigger-all")
async def trigger_all_dealers_scraping(
    scraping_type: ScrapingType = ScrapingType.INVENTORY_LIST,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db)
):
    """Trigger scraping for all active dealers."""
    # Get all active dealers with scraping enabled
    active_dealers = db.query(Dealer).filter(
        and_(
            Dealer.is_active == True,
            Dealer.scraping_enabled == True
        )
    ).all()

    if not active_dealers:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active dealers with scraping enabled found"
        )

    jobs = []
    for dealer in active_dealers:
        # Check if there's already a running job
        running_job = db.query(ScrapingLog).filter(
            and_(
                ScrapingLog.dealer_id == dealer.id,
                ScrapingLog.status.in_([ScrapingStatus.PENDING, ScrapingStatus.RUNNING])
            )
        ).first()

        if running_job:
            continue

        # Create scraping log entry
        job_id = f"scrape_{dealer.id}_{datetime.utcnow().timestamp()}"
        scraping_log = ScrapingLog(
            dealer_id=dealer.id,
            job_id=job_id,
            scraping_type=scraping_type,
            status=ScrapingStatus.PENDING,
            created_at=datetime.utcnow()
        )

        db.add(scraping_log)
        jobs.append({
            "job_id": job_id,
            "dealer": dealer.name,
            "dealer_id": dealer.id
        })

        # Queue the scraping task
        scraping_service = ScrapingService(db)
        background_tasks.add_task(
            scraping_service.scrape_dealer,
            dealer_id=dealer.id,
            job_id=job_id,
            scraping_type=scraping_type
        )

    db.commit()

    return {
        "status": "queued",
        "total_jobs": len(jobs),
        "jobs": jobs,
        "scraping_type": scraping_type.value
    }


@router.get("/jobs")
async def get_scraping_jobs(
    dealer_id: Optional[int] = None,
    status: Optional[ScrapingStatus] = None,
    scraping_type: Optional[ScrapingType] = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    """Get list of scraping jobs with filters."""
    query = db.query(ScrapingLog).join(Dealer)

    # Apply filters
    if dealer_id:
        query = query.filter(ScrapingLog.dealer_id == dealer_id)
    if status:
        query = query.filter(ScrapingLog.status == status)
    if scraping_type:
        query = query.filter(ScrapingLog.scraping_type == scraping_type)

    # Order by most recent first
    query = query.order_by(desc(ScrapingLog.created_at))

    # Apply limit
    jobs = query.limit(limit).all()

    return {
        "total": len(jobs),
        "jobs": [
            {
                "id": job.id,
                "job_id": job.job_id,
                "dealer_id": job.dealer_id,
                "dealer_name": job.dealer.name,
                "scraping_type": job.scraping_type.value,
                "status": job.status.value,
                "started_at": job.started_at.isoformat() if job.started_at else None,
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                "duration_seconds": job.duration_seconds,
                "vehicles_found": job.vehicles_found,
                "vehicles_updated": job.vehicles_updated,
                "prices_updated": job.prices_updated,
                "error_message": job.error_message,
                "created_at": job.created_at.isoformat()
            }
            for job in jobs
        ]
    }


@router.get("/jobs/{job_id}")
async def get_scraping_job(
    job_id: str,
    db: Session = Depends(get_db)
):
    """Get details of a specific scraping job."""
    job = db.query(ScrapingLog).filter(ScrapingLog.job_id == job_id).first()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scraping job with ID {job_id} not found"
        )

    return {
        "id": job.id,
        "job_id": job.job_id,
        "dealer_id": job.dealer_id,
        "dealer_name": job.dealer.name,
        "scraping_type": job.scraping_type.value,
        "status": job.status.value,
        "target_url": job.target_url,
        "target_make": job.target_make,
        "target_model": job.target_model,
        "target_vin": job.target_vin,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "duration_seconds": job.duration_seconds,
        "vehicles_found": job.vehicles_found,
        "vehicles_updated": job.vehicles_updated,
        "vehicles_added": job.vehicles_added,
        "vehicles_removed": job.vehicles_removed,
        "prices_updated": job.prices_updated,
        "pages_scraped": job.pages_scraped,
        "requests_made": job.requests_made,
        "error_message": job.error_message,
        "error_count": job.error_count,
        "retry_count": job.retry_count,
        "created_at": job.created_at.isoformat()
    }


@router.delete("/jobs/{job_id}")
async def cancel_scraping_job(
    job_id: str,
    db: Session = Depends(get_db)
):
    """Cancel a pending or running scraping job."""
    job = db.query(ScrapingLog).filter(ScrapingLog.job_id == job_id).first()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scraping job with ID {job_id} not found"
        )

    if job.status not in [ScrapingStatus.PENDING, ScrapingStatus.RUNNING]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel job with status {job.status.value}"
        )

    # Update job status
    job.status = ScrapingStatus.FAILED
    job.error_message = "Job cancelled by user"
    job.completed_at = datetime.utcnow()

    if job.started_at:
        job.calculate_duration()

    db.commit()

    # TODO: Send cancellation signal to Celery task

    return {
        "status": "cancelled",
        "job_id": job_id,
        "message": "Scraping job cancelled successfully"
    }


@router.get("/stats")
async def get_scraping_stats(
    dealer_id: Optional[int] = None,
    days: int = Query(7, ge=1, le=90),
    db: Session = Depends(get_db)
):
    """Get scraping statistics."""
    from datetime import timedelta

    since_date = datetime.utcnow() - timedelta(days=days)

    query = db.query(ScrapingLog).filter(
        ScrapingLog.created_at >= since_date
    )

    if dealer_id:
        query = query.filter(ScrapingLog.dealer_id == dealer_id)

    jobs = query.all()

    # Calculate statistics
    total_jobs = len(jobs)
    successful_jobs = len([j for j in jobs if j.status == ScrapingStatus.SUCCESS])
    failed_jobs = len([j for j in jobs if j.status == ScrapingStatus.FAILED])

    total_vehicles_found = sum(j.vehicles_found or 0 for j in jobs)
    total_vehicles_updated = sum(j.vehicles_updated or 0 for j in jobs)
    total_prices_updated = sum(j.prices_updated or 0 for j in jobs)

    avg_duration = None
    if successful_jobs > 0:
        durations = [j.duration_seconds for j in jobs
                    if j.status == ScrapingStatus.SUCCESS and j.duration_seconds]
        if durations:
            avg_duration = sum(durations) / len(durations)

    # Get status distribution
    status_distribution = {}
    for status in ScrapingStatus:
        count = len([j for j in jobs if j.status == status])
        if count > 0:
            status_distribution[status.value] = count

    return {
        "period_days": days,
        "since_date": since_date.isoformat(),
        "total_jobs": total_jobs,
        "successful_jobs": successful_jobs,
        "failed_jobs": failed_jobs,
        "success_rate": (successful_jobs / total_jobs * 100) if total_jobs > 0 else 0,
        "total_vehicles_found": total_vehicles_found,
        "total_vehicles_updated": total_vehicles_updated,
        "total_prices_updated": total_prices_updated,
        "average_duration_seconds": avg_duration,
        "status_distribution": status_distribution
    }


@router.post("/test-url")
async def test_scraping_url(
    dealer_id: int,
    test_url: str,
    db: Session = Depends(get_db)
):
    """Test a scraping URL configuration for a dealer."""
    dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()

    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dealer with ID {dealer_id} not found"
        )

    # TODO: Implement URL testing with Firecrawl
    # For now, return a placeholder response
    return {
        "status": "success",
        "dealer": dealer.name,
        "test_url": test_url,
        "message": "URL testing will be implemented with Firecrawl integration",
        "placeholder": True
    }
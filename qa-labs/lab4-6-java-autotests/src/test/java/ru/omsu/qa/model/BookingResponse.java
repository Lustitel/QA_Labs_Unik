package ru.omsu.qa.model;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

import java.util.Objects;

/**
 * POJO-модель ответа на создание бронирования (POST /booking).
 */
@JsonIgnoreProperties(ignoreUnknown = true)
public class BookingResponse {

    private int bookingid;
    private Booking booking;

    public BookingResponse() {
    }

    public BookingResponse(int bookingid, Booking booking) {
        this.bookingid = bookingid;
        this.booking = booking;
    }

    public int getBookingid() {
        return bookingid;
    }

    public void setBookingid(int bookingid) {
        this.bookingid = bookingid;
    }

    public Booking getBooking() {
        return booking;
    }

    public void setBooking(Booking booking) {
        this.booking = booking;
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) {
            return true;
        }
        if (!(o instanceof BookingResponse that)) {
            return false;
        }
        return bookingid == that.bookingid
                && Objects.equals(booking, that.booking);
    }

    @Override
    public int hashCode() {
        return Objects.hash(bookingid, booking);
    }

    @Override
    public String toString() {
        return "BookingResponse{bookingid=" + bookingid + ", booking=" + booking + '}';
    }
}
